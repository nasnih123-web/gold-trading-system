"""KNOWN_ISSUES #14 (explicit FX), #20/#32 (profiles, Iranian units), #21 (USER vs PROVIDER verification + migration)."""

from decimal import Decimal as D

from app.modules.connectors.broker import ConnectorStatus
from app.modules.connectors.registry import set_broker_override
from app.modules.instruments.contract import Spec, convert_units, size_position
from tests.test_phase1_api import SPEC, H

FULL = SPEC | {"confirm_verified": True, "source": "MT5 spec"}


def test_cross_currency_needs_explicit_rate_in_maths() -> None:
    base = dict(contract_size=D(1), tick_size=D(1), tick_value=D(1), min_volume=D(1), volume_step=D(1), verified=True)
    no_rate = Spec(**base, account_currency="USD", tick_value_currency="IRR")  # type: ignore[arg-type]
    r = size_position(no_rate, D(1000), D(100), D(90), D(1))
    assert r.status == "CURRENCY_CONVERSION_REQUIRED" and r.volume is None and r.approvable is False
    unknown_acct = Spec(**base, tick_value_currency="IRR")  # type: ignore[arg-type]
    assert size_position(unknown_acct, D(1000), D(100), D(90), D(1)).status == "CURRENCY_CONVERSION_REQUIRED"
    rated = Spec(**base, account_currency="USD", tick_value_currency="EUR", fx_rate=D("1.25"))  # type: ignore[arg-type]
    ok = size_position(rated, D(1000), D(100), D(90), D(5), include_costs=False)
    # loss per unit = 10 * 1 EUR * 1.25 = 12.5 USD; budget 50 -> 4 units
    assert ok.status == "OK" and ok.volume == D(4) and ok.conversion and ok.conversion["rate"] == "1.25" and ok.approvable


def test_units_conversion() -> None:
    assert convert_units(D("4.608"), "GRAM", "MESGHAL") == D(1)
    assert convert_units(D(1), "OUNCE", "GRAM") == D("31.1034768")
    assert convert_units(D(2), "COIN", "GRAM", from_grams=D("8.133")) == D("16.266")


def test_api_fx_profiles_units_and_user_verification(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    irr = FULL | {"account_currency": "USD", "tick_value_currency": "IRR", "unit": "GRAM"}
    r = c.put("/api/v1/instruments/IR-GOLD18/spec?profile=Broker%20A", json=irr, headers=H)
    assert r.status_code == 422 and "CURRENCY_CONVERSION_REQUIRED" in r.text
    saved = c.put("/api/v1/instruments/IR-GOLD18/spec?profile=Broker%20A", json=irr | {"confirm_verified": False}, headers=H).json()
    assert saved["verification"] == "UNVERIFIED" and saved["conversion_missing"] and "fx_rate" in saved["missing_for_sizing"]
    body = {"equity": "1000", "entry": "100", "stop": "90", "risk_pct": "1"}
    assert c.post("/api/v1/instruments/IR-GOLD18/position-size?profile=Broker%20A", json=body, headers=H).json()["status"] == \
        "CURRENCY_CONVERSION_REQUIRED"
    # inverse pair is used too
    assert c.put("/api/v1/fx-rates", json={"base": "USD", "quote": "IRR", "rate": "1000000", "source": "owner"}, headers=H).status_code == 200
    ok = c.put("/api/v1/instruments/IR-GOLD18/spec?profile=Broker%20A", json=irr, headers=H).json()
    assert ok["verification"] == "USER_VERIFIED" and ok["unit"] == "GRAM" and ok["fx_rate"] == "0.000001"
    res = c.post("/api/v1/instruments/IR-GOLD18/position-size?profile=Broker%20A", json=body, headers=H).json()
    assert res["status"] in ("OK", "BELOW_MIN_VOLUME") and res["conversion"]["from"] == "IRR"
    # the default profile is independent
    assert c.get("/api/v1/instruments/IR-GOLD18/spec", headers=H).json()["exists"] is False
    assert {p["profile"] for p in c.get("/api/v1/instruments/profiles", headers=H).json()} == {"default", "Broker A"}
    # backtests with the saved cross-currency spec carry the FX metadata
    sv = next(r["version_id"] for r in c.get("/api/v1/strategies", headers=H).json() if r["name"] == "EMA Trend Cross")
    bt = c.post("/api/v1/backtests", json={"strategy_version_id": sv, "symbol": "IR-GOLD18", "bars": 600, "use_saved_spec": True,
                                           "spec_profile": "Broker A", "save": False, "monte_carlo_runs": 0}, headers=H).json()
    assert bt["contract_spec"]["fx"]["from"] == "IRR" and bt["contract_spec"]["unit"] == "GRAM"
    assert c.get("/api/v1/instruments/units/convert?qty=4.608&from_unit=GRAM&to_unit=MESGHAL", headers=H).json()["result"] == "1"


class FakeBroker:
    name = "fake-mt5"

    def __init__(self, spec: dict) -> None:
        self.spec = spec

    def status(self) -> ConnectorStatus:
        return ConnectorStatus(self.name, "CONNECTED", "test double")

    def symbol_spec(self, symbol: str) -> dict:
        return self.spec

    def account_info(self):  # type: ignore[no-untyped-def]
        return None

    def positions(self) -> list:
        return []

    def pending_orders(self) -> list:
        return []


def test_provider_verification_only_through_connector(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=H)
    assert c.post("/api/v1/instruments/XAUUSD/spec/provider-verify", headers=H).status_code == 409  # not configured
    theirs = {k: D(SPEC[k]) for k in ("contract_size", "tick_size", "tick_value", "min_volume", "volume_step", "max_volume")}
    try:
        set_broker_override(FakeBroker(theirs | {"tick_value": D("2"), "source": "fake"}))
        bad = c.post("/api/v1/instruments/XAUUSD/spec/provider-verify", headers=H).json()
        assert bad["verification"] == "USER_VERIFIED" and bad["mismatches"][0]["field"] == "tick_value"
        set_broker_override(FakeBroker(theirs | {"source": "fake symbol_info"}))
        good = c.post("/api/v1/instruments/XAUUSD/spec/provider-verify", headers=H).json()
        assert good["verification"] == "PROVIDER_VERIFIED" and good["spec"]["provider_source"] == "fake symbol_info"
    finally:
        set_broker_override(None)
    # a request cannot claim PROVIDER_VERIFIED; any edit drops it
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC | {"verification": "PROVIDER_VERIFIED"}, headers=H).status_code == 422
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=SPEC, headers=H).json()["verification"] == "UNVERIFIED"


def test_migration_maps_verified_to_user_verified(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import sqlite3
    import uuid

    from alembic import command
    from alembic.config import Config

    db = tmp_path / "m.db"
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    import os

    old = os.environ.get("GTS_DATABASE_URL")
    os.environ["GTS_DATABASE_URL"] = f"sqlite:///{db}"
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        command.upgrade(cfg, "0004_market_datasets")
        con = sqlite3.connect(db)
        u = uuid.uuid4().hex
        con.execute("insert into users(id,email,display_name,locale,is_active,created_at,updated_at) values(?,?,?,?,1,'2026-01-01','2026-01-01')",
                    (u, "m@x", "M", "fa"))
        con.execute("insert into contract_specs(id,user_id,symbol,verification,created_at,updated_at) values(?,?,?,?,'2026-01-01','2026-01-01')",
                    (uuid.uuid4().hex, u, "XAUUSD", "VERIFIED"))
        con.commit()
        con.close()
        command.upgrade(cfg, "head")
        con = sqlite3.connect(db)
        assert con.execute("select verification, profile, unit from contract_specs").fetchone() == ("USER_VERIFIED", "default", "LOT")
        con.close()
        command.downgrade(cfg, "0004_market_datasets")
        con = sqlite3.connect(db)
        assert con.execute("select verification from contract_specs").fetchone() == ("VERIFIED",)
        con.close()
    finally:
        if old is None:
            os.environ.pop("GTS_DATABASE_URL", None)
        else:
            os.environ["GTS_DATABASE_URL"] = old
        get_settings.cache_clear()
