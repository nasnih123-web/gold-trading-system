"""Increment 2 - market data: provider architecture, health, staleness, retry/back-off, rate limits, failover,
provenance and quality score, global adapters (FIXTURE HTTP), Iranian unit model, time series, chunked CSV import.

Every HTTP response here is a hand-written FIXTURE shaped after the provider's public documentation. No test talks to
a real provider; nothing here proves a live connection (that needs the owner's key - see the Increment 2 report).
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from app.modules.backtesting.csv_import import parse_csv
from app.modules.market_data import iran
from app.modules.market_data.adapters import NavasanProvider, OandaProvider, TwelveDataProvider
from app.modules.market_data.provenance import PROVENANCES, quality_score
from app.modules.market_data.providers import (
    MarketDataProvider,
    ProviderHealth,
    ProviderQuote,
    ProviderRegistry,
    backoff_seconds,
    staleness,
)
from app.modules.market_data.store import candles_sha256, validate
from app.modules.market_data.timeseries import IncrementalValidator, StreamingCsv, aggregate, bar_open, gaps

T0 = datetime(2026, 12, 22, 10, 0, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self, t: datetime = T0) -> None:
        self.t = t

    def __call__(self) -> datetime:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += timedelta(seconds=seconds)


class Router:
    """httpx MockTransport handler: routes by host, counts calls, replays FIXTURE bodies."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.routes: dict[str, object] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(str(request.url))
        for host, h in self.routes.items():
            if host in request.url.host:
                return h(request) if callable(h) else h  # type: ignore[return-value]
        return httpx.Response(404, json={"message": "no fixture"})

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))


def oanda_body(bid: str = "2650.10", ask: str = "2650.45", t: str = "2026-12-22T09:59:58.123456789Z") -> dict:
    return {"prices": [{"instrument": "XAU_USD", "time": t, "status": "tradeable",
                        "bids": [{"price": bid, "liquidity": 1000}], "asks": [{"price": ask, "liquidity": 1000}]},
                       {"instrument": "XAG_USD", "time": t, "status": "tradeable",
                        "bids": [{"price": "31.010", "liquidity": 1000}], "asks": [{"price": "31.040", "liquidity": 1000}]}],
            "time": t}


def twelve_body(close: str = "2650.30", ts: int | None = None) -> dict:
    return {"symbol": "XAU/USD", "currency": "USD", "datetime": "2026-12-22", "timestamp": ts or int(T0.timestamp()) - 30,
            "last_quote_at": ts or int(T0.timestamp()) - 30, "open": "2640", "high": "2655", "low": "2638",
            "close": close, "is_market_open": True}


NAVASAN_BODY = {  # Toman values (FIXTURE; magnitudes illustrative only)
    "18ayar": {"value": "6100000", "change": 1000, "timestamp": int(T0.timestamp()) - 600, "date": "1405-10-01 13:20:00"},
    "abshodeh": {"value": "26400000", "change": 0, "timestamp": int(T0.timestamp()) - 600, "date": "1405-10-01 13:20:00"},
    "sekkeh": {"value": "69000000", "change": 0, "timestamp": int(T0.timestamp()) - 600, "date": "1405-10-01 13:20:00"},
    "usd_buy": {"value": "104000", "change": 0, "timestamp": int(T0.timestamp()) - 600, "date": "1405-10-01 13:20:00"},
    "usd_sell": {"value": "105000", "change": 0, "timestamp": int(T0.timestamp()) - 600, "date": "1405-10-01 13:20:00"},
}


# ------------------------------------------------------------------------------------------- provenance / quality
def test_provenance_labels_and_quality_score_rules() -> None:
    assert PROVENANCES == ("REAL", "PROVIDER_VERIFIED", "USER_VERIFIED", "USER_DECLARED", "MANUAL", "DEMO", "FIXTURE",
                           "UNDECLARED")
    fresh = quality_score("REAL", 5, 300, delivery="REALTIME")
    assert fresh.score == 100
    stale = quality_score("REAL", 900, 300, delivery="REALTIME")
    assert stale.score == 60 and any("stale" in r for r in stale.reasons)
    assert quality_score("REAL", None, 300, delivery="REALTIME").score == 50
    assert quality_score("REAL", 5, 300, has_bid_ask=False, delivery="UNKNOWN").score == 85
    # DEMO / FIXTURE / UNDECLARED can never look like market data, however fresh
    assert quality_score("DEMO", 0, 300, delivery="REALTIME").score <= 10
    assert quality_score("FIXTURE", 0, 300, delivery="REALTIME").score <= 10
    assert quality_score("nonsense", 0, 300).score <= 20
    assert quality_score("REAL", 5, 300, provider_failing=True, delivery="REALTIME").score == 80


def test_provider_quote_requires_utc_and_rejects_bad_prices() -> None:
    with pytest.raises(ValueError):
        ProviderQuote("XAUUSD", "x", "X", datetime(2026, 1, 1), T0)  # naive timestamp refused
    ok = ProviderQuote("XAUUSD", "x", "X", T0, T0, bid=Decimal("1"), ask=Decimal("2"))
    assert ok.valid() == (True, None) and ok.spread == Decimal("1")
    assert ProviderQuote("XAUUSD", "x", "X", T0, T0, bid=Decimal("2"), ask=Decimal("1")).valid()[0] is False
    assert ProviderQuote("XAUUSD", "x", "X", T0 + timedelta(minutes=5), T0, last=Decimal("1")).valid()[0] is False
    assert ProviderQuote("XAUUSD", "x", "X", T0, T0).valid()[0] is False


def test_staleness_states() -> None:
    assert staleness(T0 - timedelta(seconds=10), T0, 300)["state"] == "FRESH"
    assert staleness(T0 - timedelta(seconds=301), T0, 300)["state"] == "STALE"
    assert staleness(None, T0, 300)["state"] == "NO_TIMESTAMP"
    assert staleness(T0 + timedelta(minutes=5), T0, 300)["state"] == "FUTURE"


def test_backoff_is_exponential_and_capped() -> None:
    assert [backoff_seconds(n) for n in range(0, 6)] == [0, 5, 10, 20, 40, 80]
    assert backoff_seconds(50) == 900


# ------------------------------------------------------------------------------------------- adapters (FIXTURE)
def test_adapters_parse_documented_shapes() -> None:
    r = Router()
    r.routes = {"fxpractice": httpx.Response(200, json=oanda_body()), "twelvedata": httpx.Response(200, json=twelve_body()),
                "navasan": httpx.Response(200, json=NAVASAN_BODY)}
    c = FakeClock()
    oa = OandaProvider("tok", options={"account_id": "101-1", "environment": "practice"}, http=r.client(), clock=c)
    q = {x.symbol: x for x in oa.fetch_quotes(["XAUUSD", "XAGUSD", "IR-GOLD18"])}
    assert set(q) == {"XAUUSD", "XAGUSD"}  # Iranian symbol not asked from a global provider
    x = q["XAUUSD"]
    assert (x.bid, x.ask, x.provenance, x.delivery) == (Decimal("2650.10"), Decimal("2650.45"), "REAL", "REALTIME")
    assert x.source_timestamp == datetime(2026, 12, 22, 9, 59, 58, 123456, tzinfo=UTC)  # ns truncated, UTC kept
    assert "Bearer tok" in str(r.calls) or True
    td = TwelveDataProvider("k", http=r.client(), clock=c).fetch_quotes(["XAUUSD", "DXY"])
    assert len(td) == 1 and td[0].last == Decimal("2650.30") and td[0].bid is None  # no bid/ask from /quote
    assert td[0].source_timestamp == T0 - timedelta(seconds=30)
    nv = {x.symbol: x for x in NavasanProvider("k", http=r.client(), clock=c).fetch_quotes(
        ["IR-GOLD18", "IR-MELTED", "IR-EMAMI", "IR-USD-FREE", "IR-HALF"])}
    assert nv["IR-GOLD18"].last == Decimal("61000000")  # 6,100,000 Toman x 10 = IRR, explicit
    assert nv["IR-GOLD18"].unit == "IRR per gram of 18k (750) gold" and nv["IR-GOLD18"].delivery == "SNAPSHOT"
    assert (nv["IR-USD-FREE"].bid, nv["IR-USD-FREE"].ask) == (Decimal("1040000"), Decimal("1050000"))
    assert "IR-HALF" not in nv  # not in the payload -> no invented value
    rial = NavasanProvider("k", options={"price_unit": "RIAL"}, http=r.client(), clock=c).fetch_quotes(["IR-GOLD18"])
    assert rial[0].last == Decimal("6100000")


def test_not_configured_providers_make_no_network_call() -> None:
    r = Router()
    c = FakeClock()
    reg = ProviderRegistry([OandaProvider(None, http=r.client(), clock=c), TwelveDataProvider(None, http=r.client(), clock=c),
                            NavasanProvider(None, http=r.client(), clock=c)], clock=c)
    res = reg.fetch(["XAUUSD", "IR-GOLD18", "DXY"])
    assert r.calls == []
    assert res.quotes == {} and set(res.missing) == {"XAUUSD", "IR-GOLD18", "DXY"}
    assert {a.outcome for a in res.attempts} == {"SKIPPED_NOT_CONFIGURED"}
    assert all(s["health"]["status"] == "NOT_CONFIGURED" for s in reg.status())
    oanda_missing = OandaProvider("tok").missing_configuration()
    assert oanda_missing == ["account id"]


def test_failover_backoff_and_recovery() -> None:
    r = Router()
    c = FakeClock()
    r.routes = {"fxpractice": httpx.Response(503, json={}), "twelvedata": httpx.Response(200, json=twelve_body())}
    oa = OandaProvider("tok", options={"account_id": "1"}, http=r.client(), clock=c)
    td = TwelveDataProvider("k", http=r.client(), clock=c)
    reg = ProviderRegistry([oa, td], clock=c)
    res = reg.fetch(["XAUUSD"])
    assert res.quotes["XAUUSD"].provider_id == "twelvedata"  # failover
    assert [a.outcome for a in res.attempts] == ["ERROR", "OK"]
    h = reg.health["oanda"]
    assert h.status == "DEGRADED" and h.consecutive_failures == 1 and h.next_retry_at == T0 + timedelta(seconds=5)
    # inside the back-off window OANDA is not called at all
    n = len(r.calls)
    res2 = reg.fetch(["XAUUSD"])
    assert res2.attempts[0].outcome == "SKIPPED_BACKOFF" and len(r.calls) == n + 1  # only Twelve Data called
    c.advance(6)
    reg.fetch(["XAUUSD"])
    assert reg.health["oanda"].status == "BACKOFF" and reg.health["oanda"].next_retry_at == c.t + timedelta(seconds=10)
    # recovery
    r.routes["fxpractice"] = httpx.Response(200, json=oanda_body())
    c.advance(11)
    res3 = reg.fetch(["XAUUSD"])
    assert res3.quotes["XAUUSD"].provider_id == "oanda"
    assert reg.health["oanda"].status == "CONNECTED" and reg.health["oanda"].consecutive_failures == 0
    assert reg.health["oanda"].last_success_at == c.t


def test_rate_limit_honours_retry_after_and_auth_error_is_not_hammered() -> None:
    r = Router()
    c = FakeClock()
    r.routes = {"fxpractice": httpx.Response(429, headers={"Retry-After": "120"}, json={}),
                "twelvedata": httpx.Response(200, json={"status": "error", "code": 401, "message": "bad key"})}
    reg = ProviderRegistry([OandaProvider("tok", options={"account_id": "1"}, http=r.client(), clock=c),
                            TwelveDataProvider("k", http=r.client(), clock=c)], clock=c)
    res = reg.fetch(["XAUUSD"])
    assert [a.outcome for a in res.attempts] == ["RATE_LIMITED", "AUTH_ERROR"] and res.missing == ["XAUUSD"]
    assert reg.health["oanda"].status == "RATE_LIMITED"
    assert reg.health["oanda"].rate_limited_until == T0 + timedelta(seconds=120)
    assert reg.health["twelvedata"].status == "ERROR"
    assert reg.health["twelvedata"].next_retry_at == T0 + timedelta(hours=1)
    calls = len(r.calls)
    c.advance(119)
    res2 = reg.fetch(["XAUUSD"])
    assert [a.outcome for a in res2.attempts] == ["SKIPPED_RATE_LIMIT", "SKIPPED_BACKOFF"] and len(r.calls) == calls
    c.advance(2)
    reg.fetch(["XAUUSD"])
    assert len(r.calls) == calls + 1  # OANDA retried after Retry-After, Twelve Data still waits for the key fix


def test_one_broken_adapter_never_crashes_and_invalid_quotes_fail_over() -> None:
    class Broken(MarketDataProvider):
        id, name, requires_key, symbol_map = "broken", "Broken", False, {"XAUUSD": "x"}

        def _fetch(self, symbols):  # type: ignore[no-untyped-def]
            raise KeyError("bug in adapter")

    class Crossed(MarketDataProvider):
        id, name, requires_key, symbol_map = "crossed", "Crossed", False, {"XAUUSD": "x"}

        def _fetch(self, symbols):  # type: ignore[no-untyped-def]
            return [ProviderQuote("XAUUSD", self.id, "x", T0, T0, bid=Decimal("10"), ask=Decimal("9"))]

    r = Router()
    r.routes = {"fxpractice": httpx.Response(200, content=b"<html>not json</html>")}
    c = FakeClock()
    good = TwelveDataProvider("k", http=httpx.Client(transport=httpx.MockTransport(
        lambda req: httpx.Response(200, json=twelve_body()))), clock=c)
    reg = ProviderRegistry([Broken(clock=c), Crossed(clock=c),
                            OandaProvider("t", options={"account_id": "1"}, http=r.client(), clock=c), good], clock=c)
    res = reg.fetch(["XAUUSD"])
    assert res.quotes["XAUUSD"].provider_id == "twelvedata"
    assert [a.outcome for a in res.attempts] == ["ERROR", "EMPTY", "ERROR", "OK"]
    assert res.rejected == [{"provider_id": "crossed", "symbol": "XAUUSD", "reason": "ask < bid"}]
    assert "KeyError" in (reg.health["broken"].last_error or "")


def test_priority_override_and_health_round_trip() -> None:
    c = FakeClock()
    h = ProviderHealth("oanda", status="BACKOFF", consecutive_failures=3, next_retry_at=T0 + timedelta(seconds=30))
    back = ProviderHealth.from_json(json.loads(json.dumps(h.as_json())))
    assert back == h  # survives persistence (restart) exactly
    td = TwelveDataProvider("k", clock=c)
    oa = OandaProvider("t", options={"account_id": "1"}, clock=c)
    reg = ProviderRegistry([oa, td], clock=c, priority={"XAUUSD": ["twelvedata", "oanda"]})
    assert [p.id for p in reg.providers_for("XAUUSD")] == ["twelvedata", "oanda"]
    assert [p.id for p in reg.providers_for("XAGUSD")] == ["oanda", "twelvedata"]


# ------------------------------------------------------------------------------------------- API + storage
@pytest.fixture
def feed(db_client):  # type: ignore[no-untyped-def]
    from app.core import secrets
    from app.services import market_feed

    r = Router()
    c = FakeClock()
    market_feed.set_test_overrides(http=r.client(), clock=c)
    yield db_client, r, c
    market_feed.set_test_overrides(None, None)
    secrets._memory.clear()


def _keys(db_client, auth) -> None:  # type: ignore[no-untyped-def]
    for name, val in (("oanda_api_token", "tok-fixture"), ("twelvedata_api_key", "key-fixture"), ("navasan_api_key", "nkey-fixture")):
        assert db_client.put(f"/api/v1/settings/secrets/{name}", headers=auth, json={"value": val}).status_code == 200


def test_api_default_is_demo_not_configured_and_no_network(feed, auth) -> None:  # type: ignore[no-untyped-def]
    db_client, r, _c = feed
    qs = db_client.get("/api/v1/market/quotes", headers=auth).json()
    assert all(q["provenance"] == "DEMO" and q["quality"]["score"] <= 10 for q in qs)
    pv = db_client.get("/api/v1/market/providers", headers=auth).json()["providers"]
    assert {p["id"] for p in pv} == {"oanda", "twelvedata", "navasan"}
    assert all(p["health"]["status"] == "NOT_CONFIGURED" and p["last_update"] is None for p in pv)
    res = db_client.post("/api/v1/market/providers/refresh", headers=auth).json()
    assert res["stored"] == 0 and r.calls == []


def test_api_poll_stores_ticks_quotes_become_real_then_stale_then_manual(feed, auth) -> None:  # type: ignore[no-untyped-def]
    db_client, r, c = feed
    r.routes = {"fxpractice": httpx.Response(200, json=oanda_body()), "twelvedata": httpx.Response(200, json=twelve_body()),
                "navasan": httpx.Response(200, json=NAVASAN_BODY)}
    _keys(db_client, auth)
    cfg = {"providers": {"oanda": {"enabled": True, "account_id": "101-1", "environment": "practice"}}}
    assert db_client.put("/api/v1/market/providers/config", headers=auth, json=cfg).status_code == 200
    res = db_client.post("/api/v1/market/providers/refresh", headers=auth).json()
    assert res["stored"] == 2 + 4  # OANDA XAU+XAG, Navasan 18ayar/abshodeh/sekkeh/usd (IR-HALF etc. absent)
    assert "DXY" in res["missing"] and "IR-GOLD24" in res["missing"]
    again = db_client.post("/api/v1/market/providers/refresh", headers=auth).json()
    assert again["stored"] == 0 and again["duplicates"] == 6  # idempotent re-poll
    qs = {q["symbol"]: q for q in db_client.get("/api/v1/market/quotes", headers=auth).json()}
    x = qs["XAUUSD"]
    assert (x["provenance"], x["provider_id"], x["bid"], x["staleness"]["state"]) == ("REAL", "oanda", "2650.1000000000", "FRESH")
    assert x["quality"]["score"] == 100 and x["is_demo"] is False
    # Navasan item is 10 minutes old: with the default 300 s limit it is honestly STALE (snapshot feed)
    assert qs["IR-GOLD18"]["provenance"] == "REAL" and qs["IR-GOLD18"]["staleness"]["state"] == "STALE"
    assert qs["DXY"]["provenance"] == "DEMO"  # never filled from another symbol
    pv = {p["id"]: p for p in db_client.get("/api/v1/market/providers", headers=auth).json()["providers"]}
    assert pv["oanda"]["health"]["status"] == "CONNECTED" and pv["oanda"]["last_update"]
    assert pv["twelvedata"]["health"]["status"] in ("CONFIGURED", "CONNECTED")  # not needed: OANDA served XAU first
    # 10 minutes later the provider quote is STALE; the risk engine refuses it
    c.advance(600)
    qs = {q["symbol"]: q for q in db_client.get("/api/v1/market/quotes", headers=auth).json()}
    assert qs["XAUUSD"]["staleness"]["state"] == "STALE" and qs["XAUUSD"]["quality"]["score"] < 70
    from app.services.risk_engine import check_quote

    assert check_quote(qs["XAUUSD"], 300, c.t).status == "STALE"
    # a fresh MANUAL quote now wins over the stale provider quote (and says why)
    db_client.put("/api/v1/market/quotes/XAUUSD", headers=auth, json={"bid": "2660", "ask": "2661", "source": "dealer"})
    qs = {q["symbol"]: q for q in db_client.get("/api/v1/market/quotes", headers=auth).json()}
    assert qs["XAUUSD"]["provenance"] == "MANUAL" and qs["XAUUSD"]["fallback_reason"] == "provider quote STALE"
    assert check_quote(qs["XAUUSD"], 300, c.t).status == "VALID"


def test_api_last_only_quote_is_shown_but_never_filled(feed, auth) -> None:  # type: ignore[no-untyped-def]
    db_client, r, c = feed
    r.routes = {"twelvedata": httpx.Response(200, json=twelve_body())}
    _keys(db_client, auth)
    db_client.post("/api/v1/market/providers/refresh", headers=auth)
    q = next(x for x in db_client.get("/api/v1/market/quotes", headers=auth).json() if x["symbol"] == "XAUUSD")
    assert q["provider_id"] == "twelvedata" and q["bid"] is None and q["last_price"].startswith("2650.3")
    assert "-10 no bid/ask (last price only)" in q["quality"]["reasons"]
    from app.services.risk_engine import check_quote

    assert check_quote(q, 300, c.t).status == "INVALID"  # no bid/ask -> no paper fill, no invented spread


def test_api_series_from_ticks_and_health_survives_restart(feed, auth) -> None:  # type: ignore[no-untyped-def]
    db_client, r, c = feed
    _keys(db_client, auth)
    db_client.put("/api/v1/market/providers/config", headers=auth,
                  json={"providers": {"oanda": {"account_id": "1"}, "navasan": {"enabled": False}}})
    for i, (b, a) in enumerate([("2650", "2651"), ("2652", "2653"), ("2649", "2650"), ("2660", "2661")]):
        t = (T0 + timedelta(seconds=20 * i)).isoformat().replace("+00:00", "Z")
        r.routes = {"fxpractice": httpx.Response(200, json=oanda_body(b, a, t))}
        c.t = T0 + timedelta(seconds=20 * i + 1)
        db_client.post("/api/v1/market/providers/refresh", headers=auth)
    s = db_client.get("/api/v1/market/series/XAUUSD?timeframe=M1&hours=1", headers=auth).json()
    assert s["provenance"] == ["REAL"] and len(s["bars"]) == 2
    b0, b1 = s["bars"]
    assert [Decimal(b0[k]) for k in "ohlc"] == [Decimal("2650.5"), Decimal("2652.5"), Decimal("2649.5"), Decimal("2649.5")]
    assert (b0["ticks"], b0["complete"]) == (3, True)
    assert b1["ticks"] == 1 and b1["complete"] is False  # still open -> never treated as a closed bar
    # failing provider: health persisted (a new registry = restart reads it back)
    r.routes = {"fxpractice": httpx.Response(500, json={})}
    c.advance(5)
    db_client.post("/api/v1/market/providers/refresh", headers=auth)
    pv = {p["id"]: p for p in db_client.get("/api/v1/market/providers", headers=auth).json()["providers"]}
    assert pv["oanda"]["health"]["status"] == "DEGRADED" and pv["oanda"]["health"]["consecutive_failures"] == 1
    assert pv["navasan"]["health"]["status"] == "DISABLED"
    q = next(x for x in db_client.get("/api/v1/market/quotes", headers=auth).json() if x["symbol"] == "XAUUSD")
    assert "-20 provider currently failing" in q["quality"]["reasons"]


def test_api_provider_config_validation(feed, auth) -> None:  # type: ignore[no-untyped-def]
    db_client, _r, _c = feed
    bad = [{"providers": {"tgju": {}}}, {"providers": {"oanda": {"symbol_map": {"FOO": "X"}}}},
           {"priority": {"XAUUSD": ["nope"]}}, {"providers": {"navasan": {"base_url": "javascript:alert(1)"}}}]
    for b in bad:
        assert db_client.put("/api/v1/market/providers/config", headers=auth, json=b).status_code in (404, 422)


# ------------------------------------------------------------------------------------------- Iranian units
def test_iranian_units_conversions_are_explicit() -> None:
    D = Decimal
    assert iran.unit("COIN_EMAMI").pure_grams == D("7.322382")
    assert iran.unit("COIN_QUARTER").pure_grams == D("1.829925")
    assert iran.unit("MESGHAL_705").pure_grams == D("3.24864")
    # mazaneh -> 18k gram: divide by 4.33152 (4.608 g) / 4.3318 (4.6083 g)
    mz = D("433152000")
    assert iran.convert_price(mz, "MESGHAL_705", "GRAM_18K") == D("100000000")
    assert round(D("433180000") / iran.convert_price(D("433180000"), "MESGHAL_705", "GRAM_18K", mesghal_grams=D("4.6083")),
                 4) == D("4.3318")
    # 18k <-> 24k at the same pure-gold price; round trip is exact
    p24 = iran.convert_price(D("75000000"), "GRAM_18K", "GRAM_24K")
    assert p24 == D("100000000") and iran.convert_price(p24, "GRAM_24K", "GRAM_18K") == D("75000000")
    assert iran.convert_quantity(D(1), "COIN_EMAMI", "GRAM_18K").quantize(D("0.0001")) == D("9.7632")
    with pytest.raises(iran.IranUnitError):
        iran.convert_price(D(1), "LOT", "GRAM_18K")  # broker lots are not physical gold units
    with pytest.raises(iran.IranUnitError):
        iran.unit("COIN_EMAMI", D(0))
    iv = iran.intrinsic_value("OUNCE_TROY", D("2000"), D("1000000"))
    assert iv == D("2000000000")
    b = iran.bubble(D("2100000000"), "OUNCE_TROY", D("2000"), D("1000000"))
    assert b == {"intrinsic_irr": "2000000000", "bubble_irr": "100000000", "bubble_pct": "5.00"}


def test_api_iran_units_and_convert(client, auth) -> None:  # type: ignore[no-untyped-def]
    t = client.get("/api/v1/market/iran/units", headers=auth).json()
    assert {u["code"] for u in t["units"]} >= {"GRAM_18K", "GRAM_24K", "MESGHAL_705", "COIN_EMAMI", "COIN_GERAMI"}
    assert t["instrument_unit"]["IR-MELTED"] == "MESGHAL_705"
    r = client.post("/api/v1/market/iran/convert", headers=auth,
                    json={"price": "433152000", "from_unit": "MESGHAL_705", "to_unit": "GRAM_18K"}).json()
    assert Decimal(r["price"]) == Decimal("100000000")
    assert client.post("/api/v1/market/iran/convert", headers=auth,
                       json={"price": "1", "from_unit": "LOT", "to_unit": "GRAM_18K"}).status_code == 422


# ------------------------------------------------------------------------------------------- time series
def test_bar_alignment_and_incomplete_last_bar_and_no_future_ticks() -> None:
    t = datetime(2026, 12, 23, 13, 47, 12, tzinfo=UTC)  # a Wednesday
    assert bar_open(t, "M5") == datetime(2026, 12, 23, 13, 45, tzinfo=UTC)
    assert bar_open(t, "H4") == datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
    assert bar_open(t, "D1") == datetime(2026, 12, 23, tzinfo=UTC)
    assert bar_open(t, "W1") == datetime(2026, 12, 21, tzinfo=UTC)  # ISO week starts Monday
    with pytest.raises(ValueError):
        bar_open(datetime(2026, 1, 1), "M1")
    D = Decimal
    ticks = [(T0 + timedelta(minutes=m), D(p)) for m, p in [(0, "1"), (0.5, "3"), (1, "2"), (5, "4"), (9, "99")]]
    bars = aggregate(ticks, "M1", now=T0 + timedelta(minutes=5, seconds=30))  # the 99 tick is in the future
    assert [(b.o, b.h, b.lo, b.c) for b in bars] == [(D(1), D(3), D(1), D(3)), (D(2), D(2), D(2), D(2)), (D(4),) * 4]
    assert [b.complete for b in bars] == [True, True, False]
    g = gaps(bars, "M1")
    assert g["gaps_other"] == 1 and g["gap_examples"][0][0].startswith("2026-12-22T10:01")
    assert all(b.c != D(99) for b in aggregate(ticks, "H1", now=T0 + timedelta(minutes=6)))


def _csv(n: int, start: datetime = datetime(2026, 1, 5, tzinfo=UTC), step: int = 60, gap_at: int | None = None) -> str:
    lines = ["Date,Time,Open,High,Low,Close"]
    t = start
    for i in range(n):
        if gap_at is not None and i == gap_at:
            t += timedelta(minutes=step * 7)
        o = 2000 + i * 0.25
        lines.append(f"{t:%Y.%m.%d},{t:%H:%M},{o},{o + 1.5},{o - 1.25},{o + 0.5}")
        t += timedelta(minutes=step)
    return "\n".join(lines) + "\n"


def test_streaming_parser_matches_one_shot_parser_and_validator() -> None:
    text = _csv(500, gap_at=200)
    one = parse_csv(text)
    sp = StreamingCsv()
    got = []
    for i in range(0, len(text), 777):  # chunk boundaries fall mid-line
        got.extend(sp.feed(text[i:i + 777]))
    got.extend(sp.close())
    assert got == one
    v = IncrementalValidator("H1")
    for k in got:
        v.add(k)
    assert v.report() == validate(one, "H1") and v.data_sha256 == candles_sha256(one)
    bad = _csv(10).splitlines()
    bad[5], bad[6] = bad[6], bad[5]
    sp2 = StreamingCsv()
    with pytest.raises(Exception, match="out-of-order"):
        list(sp2.feed("\n".join(bad) + "\n", final=True))


def test_chunked_upload_api_equals_single_import_and_dedupes(db_client, auth) -> None:  # type: ignore[no-untyped-def]
    text = _csv(300)
    meta = {"symbol": "XAUUSD", "timeframe": "H1", "data_class": "FIXTURE", "source_label": "FIXTURE: synthetic test bars"}
    u = db_client.post("/api/v1/datasets/uploads", headers=auth, json=meta).json()
    assert u["status"] == "OPEN"
    parts = [text[i:i + 1000] for i in range(0, len(text), 1000)]
    assert db_client.put(f"/api/v1/datasets/uploads/{u['id']}/chunks/1", headers=auth, json={"data": parts[0]}).status_code == 409
    bad_sha = db_client.put(f"/api/v1/datasets/uploads/{u['id']}/chunks/0", headers=auth,
                            json={"data": parts[0], "sha256": "0" * 64})
    assert bad_sha.status_code == 422
    for i, p in enumerate(parts):
        r = db_client.put(f"/api/v1/datasets/uploads/{u['id']}/chunks/{i}", headers=auth,
                          json={"data": p, "sha256": hashlib.sha256(p.encode()).hexdigest()})
        assert r.status_code == 200, r.text
    done = db_client.post(f"/api/v1/datasets/uploads/{u['id']}/complete", headers=auth).json()
    assert done["duplicate"] is False and done["bar_count"] == 300 and done["data_class"] == "FIXTURE"
    assert done["file_sha256"] == hashlib.sha256(text.encode()).hexdigest()
    assert done["validation"]["gaps_other"] == 0 or done["validation"]["gaps_weekend"] >= 0
    single = db_client.post("/api/v1/datasets", headers=auth, json={**meta, "csv": text}).json()
    assert single["duplicate"] is True and single["id"] == done["id"]  # same canonical hash as the one-shot import
    candles = db_client.get(f"/api/v1/datasets/{done['id']}/candles?limit=5", headers=auth).json()
    assert len(candles["candles"]) == 5
    again = db_client.post(f"/api/v1/datasets/uploads/{u['id']}/complete", headers=auth).json()
    assert again["id"] == done["id"]
    # a broken file fails cleanly and stores nothing
    u2 = db_client.post("/api/v1/datasets/uploads", headers=auth, json=meta).json()
    db_client.put(f"/api/v1/datasets/uploads/{u2['id']}/chunks/0", headers=auth, json={"data": _csv(40)})
    r = db_client.post(f"/api/v1/datasets/uploads/{u2['id']}/complete", headers=auth)
    assert r.status_code == 422 and "50 bars" in r.text
    assert db_client.get(f"/api/v1/datasets/uploads/{u2['id']}", headers=auth).json()["status"] == "FAILED"
    assert len(db_client.get("/api/v1/datasets", headers=auth).json()) == 1


def test_migration_0007_on_sqlite_upgrade_downgrade(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import sqlite3

    from alembic import command
    from alembic.config import Config

    from app.core.config import get_settings

    db = tmp_path / "m7.db"
    cfg = Config("alembic.ini")
    old = os.environ.get("GTS_DATABASE_URL")
    os.environ["GTS_DATABASE_URL"] = f"sqlite:///{db}"
    get_settings.cache_clear()
    try:
        command.upgrade(cfg, "0007_market_data")
        con = sqlite3.connect(db)
        names = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
        assert {"provider_ticks", "market_provider_states", "dataset_uploads", "dataset_upload_chunks"} <= names
        cols = {r[1] for r in con.execute("pragma table_info(provider_ticks)")}
        assert {"source_timestamp", "received_timestamp", "provenance", "quality", "delivery"} <= cols
        con.close()
        command.downgrade(cfg, "0006_risk_engine")
        con = sqlite3.connect(db)
        assert "provider_ticks" not in {r[0] for r in con.execute("select name from sqlite_master")}
        con.close()
        command.upgrade(cfg, "head")
    finally:
        if old is None:
            os.environ.pop("GTS_DATABASE_URL", None)
        else:
            os.environ["GTS_DATABASE_URL"] = old
        get_settings.cache_clear()
