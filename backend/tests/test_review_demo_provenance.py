"""Review finding N7: balance, equity and P&L built on synthetic DEMO quotes carry DEMO provenance wherever they are
shown (account, position, portfolio summary, risk state). Quotes here are the app's own DEMO quotes and a MANUAL test
quote; nothing is market data."""

from __future__ import annotations

from tests.test_inc01_risk_engine import FULL
from tests.test_phase1_api import H


def _account(c, alias: str) -> dict:  # type: ignore[no-untyped-def]
    r = c.post("/api/v1/accounts", json={"alias": alias, "account_type": "PAPER", "currency": "USD", "initial_balance": "10000"},
               headers=H)
    assert r.status_code == 201, r.text
    return r.json()


def _buy(c, acc: dict, key: str, sl: str) -> dict:  # type: ignore[no-untyped-def]
    r = c.post("/api/v1/execution/orders", json={"account_id": acc["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1",
                                                 "stop_loss": sl, "idempotency_key": key}, headers=H)
    assert r.status_code == 200 and r.json()["order"]["status"] == "FILLED", r.text
    return r.json()


def _acc(c, aid: str) -> dict:  # type: ignore[no-untyped-def]
    return next(a for a in c.get("/api/v1/accounts", headers=H).json() if a["id"] == aid)


def test_equity_and_pnl_from_demo_quotes_are_flagged_demo(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=H).status_code == 200
    demo_acc = _account(c, "Demo-priced")
    fresh = _acc(c, demo_acc["id"])
    assert fresh["provenance"] is None and fresh["demo_derived"] is False  # no price used yet: nothing to flag
    q = next(x for x in c.get("/api/v1/market/quotes", headers=H).json() if x["symbol"] == "XAUUSD")
    assert q["data_quality"] == "DEMO"  # no provider and no manual quote: the synthetic quote
    res = _buy(c, demo_acc, "demo-prov-1", sl=str(round(float(q["bid"]) - 20, 2)))
    assert res["price_source"] == "DEMO"
    a = _acc(c, demo_acc["id"])
    assert a["demo_derived"] is True and a["provenance"] == "DEMO" and "DEMO" in a["price_sources"]
    assert a["provenance_warning"] and "not a market result" in a["provenance_warning"]
    pos = c.get("/api/v1/execution/positions", headers=H).json()
    assert pos[0]["price_provenance"] == "DEMO" and pos[0]["demo_derived"] is True
    risk = c.get("/api/v1/trading/risk/state", headers=H)  # the risk state view shows the same equity snapshot
    assert risk.status_code == 200, risk.text
    eq = next(x for x in risk.json() if x["account_id"] == demo_acc["id"])["equity"]
    assert eq["demo_derived"] is True and eq["provenance"] == "DEMO" and eq["positions"][0]["quote_source"] == "DEMO"
    # closing on a MANUAL quote does not wash out the DEMO fill: realized P&L stays DEMO provenance
    assert c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2650.0", "ask": "2650.3", "source": "test quote"},
                 headers=H).status_code == 200
    closed = c.post(f"/api/v1/execution/positions/{pos[0]['id']}/close", headers=H)
    assert closed.status_code == 200, closed.text
    assert closed.json()["price_sources"] == ["DEMO", "MANUAL"] and closed.json()["price_provenance"] == "DEMO"
    assert _acc(c, demo_acc["id"])["demo_derived"] is True
    # an account traded only on the MANUAL quote is not DEMO; the per-currency total is, because one account is
    manual_acc = _account(c, "Manual-priced")
    _buy(c, manual_acc, "manual-prov-1", sl="2640.3")
    m = _acc(c, manual_acc["id"])
    assert m["demo_derived"] is False and m["provenance"] == "MANUAL" and m["provenance_warning"] is None
    usd = next(x for x in c.get("/api/v1/portfolio/summary", headers=H).json()["by_currency"] if x["currency"] == "USD")
    assert usd["demo_derived"] is True and usd["provenance"] == "DEMO" and usd["provenance_warning"]
