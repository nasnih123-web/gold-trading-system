"""Phase 3: paper execution with idempotency, risk gate, emergency stop, reconciliation; live stays locked."""

from tests.test_phase1_api import SPEC, H

FULL = SPEC | {"confirm_verified": True, "source": "MT5 spec"}


def _setup(c, balance="10000"):  # type: ignore[no-untyped-def]
    c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=H)
    c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2650.0", "ask": "2650.3", "source": "test quote"}, headers=H)
    return c.post("/api/v1/accounts", json={"alias": "Paper", "account_type": "PAPER", "currency": "USD", "initial_balance": balance},
                  headers=H).json()


def _order(c, acc, key, **kw):  # type: ignore[no-untyped-def]
    body = {"account_id": acc["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1", "stop_loss": "2640", "take_profit": "2670",
            "idempotency_key": key} | kw
    return c.post("/api/v1/execution/orders", json=body, headers=H)


def test_paper_fill_pnl_idempotency_and_close(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    assert acc["balance"] == "10000" and acc["connection"] == "SIMULATED"
    r = _order(c, acc, "order-key-0001").json()
    o = r["order"]
    assert o["status"] == "FILLED" and o["executed_price"] == "2650.3" and o["mode"] == "PAPER" and r["price_source"] == "MANUAL"
    assert _order(c, acc, "order-key-0001").json()["idempotent_replay"] is True  # same key + same request
    conflict = _order(c, acc, "order-key-0001", volume="0.2")
    assert conflict.status_code == 409 and conflict.json()["error"] == "IDEMPOTENCY_CONFLICT"
    pos = c.get("/api/v1/execution/positions", headers=H).json()
    assert len(pos) == 1 and pos[0]["unrealized_pnl"] == "-3.00"  # (2650.0-2650.3)*0.1*100
    c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2660.0", "ask": "2660.3", "source": "test"}, headers=H)
    closed = c.post(f"/api/v1/execution/positions/{pos[0]['id']}/close", headers=H).json()
    # gross 97.00, commission 3.5*0.1 per side x2 = 0.70
    assert closed["status"] == "CLOSED" and closed["realized_pnl"] == "96.3"
    a2 = c.get("/api/v1/accounts", headers=H).json()[0]
    assert a2["balance"] == "10096.3"
    rec = c.get(f"/api/v1/accounts/{acc['id']}/reconcile", headers=H).json()
    assert rec["consistent"] is True and rec["issues"] == []


def test_spec_required_and_never_upsized(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = c.post("/api/v1/accounts", json={"alias": "P", "account_type": "PAPER", "currency": "USD", "initial_balance": "1000"},
                 headers=H).json()
    r = _order(c, acc, "nospec-00001")
    assert r.status_code == 422 and r.json()["error"] == "INCOMPLETE_SPEC"
    _setup(c)
    small = _order(c, acc, "small-000001", volume="0.001")
    assert small.json()["error"] == "BELOW_MIN_VOLUME"


def test_risk_gate_rejects_and_sl_tp_and_limit_orders(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c, "1000")
    c.put("/api/v1/trading/risk/draft", json={"risk_per_trade": "1", "maximum_positions": 1, "daily_loss_limit": "3",
                                             "maximum_drawdown": "10"}, headers=H)
    big = _order(c, acc, "risky-000001", volume="0.5").json()  # 10.3*0.5*100 = 515 > 1% of 1000
    assert big["order"]["status"] == "REJECTED" and "RISK_PER_TRADE" in big["order"]["reason"]
    nostop = _order(c, acc, "nostop-00001", stop_loss=None).json()
    assert nostop["order"]["status"] == "REJECTED" and "NO_STOP_LOSS" in nostop["order"]["reason"]
    ok = _order(c, acc, "ok-000000001", volume="0.01", stop_loss="2645").json()
    assert ok["order"]["status"] == "FILLED"
    second = _order(c, acc, "second-00001", volume="0.01", stop_loss="2645").json()
    assert "MAX_POSITIONS" in second["order"]["reason"]
    # stop loss hit on the next poll
    c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2644.0", "ask": "2644.3", "source": "test"}, headers=H)
    assert c.post("/api/v1/execution/process", headers=H).json()["closed"] == 1
    closed = c.get("/api/v1/execution/positions?status=CLOSED", headers=H).json()[0]
    assert closed["close_reason"] == "STOP_LOSS"
    lim = _order(c, acc, "limit-000001", volume="0.01", order_type="LIMIT", price="2640", stop_loss="2635", take_profit="2650").json()
    assert lim["order"]["status"] == "PENDING"
    c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2639.7", "ask": "2640.0", "source": "test"}, headers=H)
    assert c.post("/api/v1/execution/process", headers=H).json()["filled"] == 1


def test_emergency_stop_cancel_close(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    _order(c, acc, "pos-00000001")
    _order(c, acc, "pend-0000001", order_type="LIMIT", price="2600", stop_loss="2590", take_profit="2700")
    assert c.post("/api/v1/execution/emergency/stop-new-trades", headers=H).json()["stop_new_trades"] is True
    blocked = _order(c, acc, "blocked-0001")
    assert blocked.status_code == 423 and blocked.json()["error"] == "EMERGENCY_STOP"
    assert c.post("/api/v1/execution/emergency/cancel-pending", headers=H).json()["cancelled_orders"] == 1
    assert len(c.post("/api/v1/execution/emergency/close-all", headers=H).json()["closed_positions"]) == 1
    assert c.get("/api/v1/execution/positions", headers=H).json() == []
    c.post("/api/v1/execution/emergency/resume", headers=H)
    assert _order(c, acc, "after-000001").json()["order"]["status"] == "FILLED"


def test_live_is_locked_even_when_enabled(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _setup(c)
    live = c.post("/api/v1/accounts", json={"alias": "Real", "account_type": "MT5_LIVE", "currency": "USD"}, headers=H).json()
    r = _order(c, live, "live-0000001")
    assert r.status_code == 423 and r.json()["error"] == "LIVE_LOCKED"
    assert c.put("/api/v1/settings/live-trading", json={"enabled": True, "phrase": "ENABLE LIVE TRADING"}, headers=H).status_code == 409
    assert c.post("/api/v1/trading/risk/confirm", json={"confirm": True, "phrase": "yes"}, headers=H).status_code == 422
    c.put("/api/v1/trading/risk/draft", json={"risk_per_trade": "1", "maximum_positions": 2, "daily_loss_limit": "3",
                                             "maximum_drawdown": "10"}, headers=H)
    conf = c.post("/api/v1/trading/risk/confirm", json={"confirm": True, "phrase": "I CONFIRM THESE RISK LIMITS"}, headers=H).json()
    assert conf["status"] == "CONFIRMED" and conf["enabled"] is True
    assert c.put("/api/v1/settings/live-trading", json={"enabled": True, "phrase": "nope"}, headers=H).status_code == 422
    st = c.put("/api/v1/settings/live-trading", json={"enabled": True, "phrase": "ENABLE LIVE TRADING"}, headers=H).json()
    assert st["locked"] is True and st["live_requested"] is True
    assert any(x.startswith("LIVE_ADAPTER_NOT_INCLUDED") for x in st["reasons"])
    assert _order(c, live, "live-0000002").status_code == 423
    assert c.post("/api/v1/trading/orders", headers=H).status_code == 423
    # manual (non-paper) ledger records are MANUALLY_ENTERED and can be owner-confirmed
    e = c.post(f"/api/v1/accounts/{live['id']}/ledger", json={"entry_type": "DEPOSIT", "amount": "50", "reference": "bank"},
               headers=H).json()
    assert e["verification"] == "MANUALLY_ENTERED" and e["data_source"] == "MANUAL"
    assert c.post(f"/api/v1/ledger/{e['id']}/confirm", headers=H).json()["verification"] == "CONFIRMED"
    summary = c.get("/api/v1/portfolio/summary", headers=H).json()
    assert summary["accounts"] == 2 and set(summary["data_sources"]) == {"PAPER", "MANUAL"}
