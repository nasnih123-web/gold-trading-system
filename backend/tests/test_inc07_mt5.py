"""Increment 7 - MT5 read-only connector hardening (mission section 9).

Every MT5 value below comes from tests/fixtures/fake_mt5.py, a FIXTURE fake of the MetaTrader5 package: it is not a
terminal, not a broker, and not real account data. A real read-only demo test needs a Windows MT5 terminal and an
authorised demo account, which CI does not have: that test is BLOCKED (see docs/reports/INCREMENT_07_MT5.md).
"""

from __future__ import annotations

import ast
import pathlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.modules.connectors.mt5 import READ_FUNCTIONS, MT5Error, MT5ReadConnector
from tests.fixtures.fake_mt5 import FakeMT5
from tests.test_phase1_api import SPEC, H

CFG = {"enabled": True, "login": "5012345", "server": "Fixture-Demo", "symbol_map": {"XAUUSD": "XAUUSD.m"}, "stale_after_seconds": 30}
APP = pathlib.Path(__file__).resolve().parents[1] / "app"
MT5_PY = APP / "modules" / "connectors" / "mt5.py"


class Clock:
    def __init__(self) -> None:
        self.t = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.t

    def advance(self, s: float) -> None:
        self.t += timedelta(seconds=s)


def _conn(fake: FakeMT5 | None = None, cfg: dict | None = None, pw: str | None = "pw-fixture"):  # type: ignore[no-untyped-def]
    fake = fake or FakeMT5()
    clock = Clock()
    return MT5ReadConnector(cfg or CFG, pw, loader=lambda: fake, clock=clock), fake, clock


# ---------------------------------------------------------------------------------------------- no order path exists
def test_module_has_no_order_or_modify_calls_ast_and_text() -> None:
    src = MT5_PY.read_text(encoding="utf-8")
    tree = ast.parse(src)
    forbidden = {"order_send", "order_check", "order_calc_margin", "order_calc_profit", "positions_modify", "symbol_select",
                 "market_book_add"}
    attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    called = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    strings = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert not (attrs & forbidden) and not (strings & forbidden)
    assert "login" not in called  # credentials go to initialize(); mt5.login() is never called (account.login is read)
    assert set(READ_FUNCTIONS) == {"initialize", "shutdown", "last_error", "version", "terminal_info", "account_info", "symbol_info",
                                   "positions_get", "orders_get"}
    # every getattr(mod, fn) goes through _read, which refuses (explicit raise, not assert) any fn not in READ_FUNCTIONS
    assert "if fn not in READ_FUNCTIONS:" in src and "assert fn in READ_FUNCTIONS" not in src


def test_no_order_send_anywhere_in_the_backend() -> None:
    hits = [str(p) for p in APP.rglob("*.py") if "order_send" in p.read_text(encoding="utf-8") or "order_check" in p.read_text(encoding="utf-8")]
    assert hits == []


def test_fake_records_only_read_calls() -> None:
    c, fake, _ = _conn()
    c.status()
    c.account_info()
    c.symbol_spec("XAUUSD")
    c.positions()
    c.pending_orders()
    c.shutdown()
    assert set(fake.calls) <= set(READ_FUNCTIONS)
    with pytest.raises(AttributeError):
        fake.order_send  # noqa: B018 - the fake refuses anything that is not a read


# ---------------------------------------------------------------------------------------------- connect / validation
def test_connected_only_after_validated_response() -> None:
    c, fake, clock = _conn()
    st = c.status()
    assert st.status == "CONNECTED" and "Fixture-Demo" in st.detail
    assert c.validated_at == clock.t and c.last_successful_sync == clock.t
    assert fake.init_kwargs == {"login": 5012345, "password": "pw-fixture", "server": "Fixture-Demo", "timeout": 10000}
    h = c.health(refresh=False)
    assert h["account"] == {"login_masked": "****345", "server": "Fixture-Demo", "currency": "USD", "leverage": 100, "trade_mode": "DEMO"}
    assert h["terminal"]["connected"] is True and h["read_only"] is True


@pytest.mark.parametrize(("setup", "code"), [
    (lambda f: setattr(f, "account_none", True), "NO_ACCOUNT_INFO"),       # account_info() may return None
    (lambda f: setattr(f, "login", 999), "LOGIN_MISMATCH"),                # login verification
    (lambda f: setattr(f, "server", "Other-Live"), "SERVER_MISMATCH"),     # server verification
    (lambda f: setattr(f, "terminal_connected", False), "TERMINAL_NOT_CONNECTED"),
    (lambda f: setattr(f, "fail_initialize", True), "INITIALIZE_FAILED"),
])
def test_never_connected_without_a_valid_response(setup, code) -> None:  # type: ignore[no-untyped-def]
    c, fake, _ = _conn()
    setup(fake)
    st = c.status()
    assert st.status == "ERROR" and st.detail.startswith(code)
    assert c.state == "ERROR" and c.validated_at is None and c.last_error["code"] == code
    if code != "INITIALIZE_FAILED" or fake.initialized is False:
        assert fake.shutdowns >= 1  # the half-open link is released


def test_not_configured_and_not_available() -> None:
    c, fake, _ = _conn(pw=None)
    assert c.status().status == "NOT_CONFIGURED" and fake.calls == []

    def missing():  # type: ignore[no-untyped-def]
        raise MT5Error("NOT_AVAILABLE", "Python package MetaTrader5 is not installed")

    c2 = MT5ReadConnector(CFG, "pw", loader=missing)
    assert c2.status().status == "NOT_AVAILABLE"
    real = MT5ReadConnector(CFG, "pw")  # the real loader on a non-Windows CI runner / without the package
    assert real.status().status in ("NOT_AVAILABLE", "ERROR")


# ---------------------------------------------------------------------------------------------- stale / disconnect / restart
def test_stale_connected_state_is_revalidated() -> None:
    c, fake, clock = _conn()
    c.status()
    n = fake.calls.count("terminal_info")
    clock.advance(10)
    c.status()
    assert fake.calls.count("terminal_info") == n  # fresh: trusted
    clock.advance(31)
    assert c.status().status == "CONNECTED"
    assert fake.calls.count("terminal_info") == n + 1 and c.validated_at == clock.t  # stale: validated again


def test_disconnect_detection_and_terminal_restart_reconnects() -> None:
    c, fake, clock = _conn()
    assert c.status().status == "CONNECTED"
    fake.ipc_lost = True  # the terminal was closed / restarted: every call fails with -10004
    clock.advance(1)
    with pytest.raises(MT5Error) as e:
        c.positions()
    assert e.value.code == "DISCONNECTED" and c.state == "DISCONNECTED" and fake.shutdowns == 1
    # the terminal is back: the next read reconnects (new initialize) and validates before answering
    fake.ipc_lost = False
    rows = c.positions()
    assert rows[0]["ticket"] == "11" and c.state == "CONNECTED" and fake.calls.count("initialize") == 2


def test_stale_ping_failure_marks_disconnected_then_backoff() -> None:
    c, fake, clock = _conn()
    c.status()
    fake.ipc_lost = True
    fake.fail_initialize = True
    clock.advance(31)
    st = c.status()
    assert st.status == "ERROR" and c.reconnect_attempts == 1
    # inside the backoff window no new initialize is attempted
    n = fake.calls.count("initialize")
    clock.advance(1)
    assert c.status().detail.startswith("BACKOFF") and fake.calls.count("initialize") == n
    clock.advance(5)
    fake.fail_initialize = False
    assert c.status().status == "CONNECTED" and c.reconnect_attempts == 0


def test_shutdown_releases_resources_and_context_manager() -> None:
    fake = FakeMT5()
    with MT5ReadConnector(CFG, "pw", loader=lambda: fake) as c:
        c.status()
    assert fake.shutdowns == 1 and c.state == "DISCONNECTED" and c._mod is None
    c.shutdown()
    assert fake.shutdowns == 1  # idempotent


# ---------------------------------------------------------------------------------------------- reads
def test_account_specs_positions_orders() -> None:
    c, _, clock = _conn()
    a = c.account_info()
    assert a["currency"] == "USD" and a["leverage"] == 100 and a["margin"] == "265.0" and a["margin_free"] == "9747.3"
    assert a["login_masked"] == "****345" and "5012345" not in str(a)
    s = c.symbol_spec("XAUUSD")
    assert s["broker_symbol"] == "XAUUSD.m" and s["contract_size"] == Decimal("100.0") and s["tick_size"] == Decimal("0.01")
    assert s["tick_value"] == Decimal("1.0") and (s["min_volume"], s["volume_step"], s["max_volume"]) == (Decimal("0.01"), Decimal("0.01"), Decimal("50.0"))
    assert s["verification"] == "PROVIDER_VERIFIED" and s["provider_verified_at"] == clock.t.isoformat()
    assert c.symbol_spec("XAGUSD") is None  # not offered / not in Market Watch: nothing invented
    p = c.positions()[0]
    assert (p["side"], p["volume"], p["entry_price"], p["swap"]) == ("BUY", "0.1", "2650.1", "-0.4")
    o = c.pending_orders()[0]
    assert (o["ticket"], o["volume"], o["price"]) == ("21", "0.2", "2600.0")


def test_configurable_symbol_mapping() -> None:
    c, _, _ = _conn(cfg=CFG | {"symbol_map": {}, "symbol_suffix": ".m"})
    assert c.broker_symbol("XAUUSD") == "XAUUSD.m" and c.symbol_spec("XAUUSD")["broker_symbol"] == "XAUUSD.m"
    c2, _, _ = _conn(cfg=CFG | {"symbol_map": {"XAUUSD": "GOLD"}, "symbol_suffix": ".m"})
    assert c2.broker_symbol("XAUUSD") == "GOLD"  # explicit mapping wins over the suffix


# ---------------------------------------------------------------------------------------------- API (FIXTURE fake)
@pytest.fixture
def fake_api(db_client):  # type: ignore[no-untyped-def]
    from app.modules.connectors import registry

    fake = FakeMT5()
    registry.set_mt5_loader_override(lambda: fake)
    r = db_client.put("/api/v1/settings/mt5", json={"enabled": True, "login": "5012345", "server": "Fixture-Demo",
                                                    "symbol_map": {"XAUUSD": "XAUUSD.m"}}, headers=H)
    assert r.status_code == 200, r.text
    db_client.put("/api/v1/settings/secrets/mt5_password", json={"value": "pw-fixture"}, headers=H)
    yield db_client, fake
    registry.set_mt5_loader_override(None)


def test_health_endpoint_and_persisted_last_sync(fake_api) -> None:  # type: ignore[no-untyped-def]
    c, fake = fake_api
    h = c.get("/api/v1/settings/mt5/health", headers=H).json()
    assert h["status"] == "CONNECTED" and h["read_only"] and h["last_successful_sync"] and h["account"]["login_masked"] == "****345"
    conns = c.get("/api/v1/settings/connectors", headers=H).json()
    assert next(x for x in conns if x["kind"] == "broker")["status"] == "CONNECTED"
    # same configuration -> same connector (one terminal link); a config change shuts the old link down
    c.get("/api/v1/settings/mt5/health", headers=H)
    assert fake.calls.count("initialize") == 1
    c.put("/api/v1/settings/mt5", json={"enabled": True, "login": "5012345", "server": "Fixture-Demo", "symbol_suffix": ".m"}, headers=H)
    last = c.get("/api/v1/settings/mt5/health", headers=H).json()
    assert fake.shutdowns >= 1 and fake.calls.count("initialize") == 2
    # after a restart the persisted last sync is still shown
    from app.modules.connectors import registry

    registry.shutdown_all()
    fake.account_none = True
    h2 = c.get("/api/v1/settings/mt5/health", headers=H).json()
    assert h2["status"] == "ERROR" and h2["last_error"]["code"] == "NO_ACCOUNT_INFO"
    assert h2["last_successful_sync"] == last["last_successful_sync"] and "persisted" in h2["last_successful_sync_source"]


def test_provider_verify_uses_mt5_spec(fake_api) -> None:  # type: ignore[no-untyped-def]
    c, _ = fake_api
    full = SPEC | {"confirm_verified": True, "source": "owner"}
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=full | {"max_volume": "50"}, headers=H).status_code == 200
    r = c.post("/api/v1/instruments/XAUUSD/spec/provider-verify", headers=H).json()
    assert r["verification"] == "PROVIDER_VERIFIED", r
    assert "MT5 symbol_info(XAUUSD.m) on Fixture-Demo" in r["spec"]["provider_source"]


# ---------------------------------------------------------------------------------------------- review N2
@pytest.mark.parametrize("fn", ["order_send", "order_check", "positions_total_close", "anything"])
def test_read_guard_refuses_non_read_functions_explicitly(fn: str) -> None:
    c, fake, _ = _conn()
    with pytest.raises(MT5Error) as ei:
        c._read(fn)
    assert ei.value.code == "READ_ONLY_VIOLATION"
    assert fake.calls == []  # refused before the terminal is even touched


def test_read_guard_holds_under_python_optimize() -> None:
    """`python -O` strips assert statements; the guard must not be one."""
    import subprocess
    import sys

    code = ("from app.modules.connectors.mt5 import MT5ReadConnector, MT5Error\n"
            "c = MT5ReadConnector({'login': 1, 'server': 'x', 'enabled': True}, 'pw', loader=lambda: None)\n"
            "try:\n    c._read('order_send')\nexcept MT5Error as e:\n    print(e.code)\n")
    out = subprocess.run([sys.executable, "-O", "-c", code], capture_output=True, text=True, timeout=60,  # noqa: S603
                         cwd=pathlib.Path(__file__).resolve().parents[1])
    assert out.stdout.strip() == "READ_ONLY_VIOLATION", out.stderr
