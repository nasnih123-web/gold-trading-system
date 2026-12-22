"""Increment 1 - risk engine (mission section 3.8). Every amount below is computed by hand in the comments.

XAUUSD spec (tests.test_phase1_api.SPEC): contract 100, tick 0.01, tick value 1 USD -> 100 USD per 1.0 price move per
lot; spread 0.3; commission 3.5 per lot per side; leverage 100; volume 0.01..50 step 0.01.
"""

from __future__ import annotations

import os
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from tests.test_phase1_api import SPEC, H

FULL = SPEC | {"confirm_verified": True, "source": "MT5 spec"}
D = Decimal


# ---------------------------------------------------------------------------------------------- helpers
def _quote(c, bid, ask, symbol="XAUUSD"):  # type: ignore[no-untyped-def]
    r = c.put(f"/api/v1/market/quotes/{symbol}", json={"bid": str(bid), "ask": str(ask), "source": "test quote"}, headers=H)
    assert r.status_code == 200, r.text


def _account(c, balance="10000", currency="USD"):  # type: ignore[no-untyped-def]
    r = c.post("/api/v1/accounts", json={"alias": f"Paper {currency}", "account_type": "PAPER", "currency": currency,
                                         "initial_balance": balance}, headers=H)
    assert r.status_code == 201, r.text
    return r.json()


def _setup(c, balance="10000"):  # type: ignore[no-untyped-def]
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=H).status_code == 200
    _quote(c, "2650.0", "2650.3")
    return _account(c, balance)


def _order(c, acc, key, **kw):  # type: ignore[no-untyped-def]
    body = {"account_id": acc["id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1", "stop_loss": "2640.3",
            "idempotency_key": key} | kw
    return c.post("/api/v1/execution/orders", json=body, headers=H)


def _draft(c, **limits):  # type: ignore[no-untyped-def]
    r = c.put("/api/v1/trading/risk/draft", json={k: (str(v) if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool)
                                                       and k not in ("maximum_positions", "consecutive_loss_limit",
                                                                     "expected_holding_nights", "quote_max_age_seconds") else v)
                                                   for k, v in limits.items()}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def _acc(c, acc_id):  # type: ignore[no-untyped-def]
    return next(a for a in c.get("/api/v1/accounts", headers=H).json() if a["id"] == acc_id)


def _state(c, acc_id):  # type: ignore[no-untyped-def]
    return next(s for s in c.get("/api/v1/trading/risk/state", headers=H).json() if s["account_id"] == acc_id)


def _age_quotes(engine, seconds: int) -> None:
    """Make every stored manual quote `seconds` old (simulates time passing without a new quote)."""
    from app.models import AppSetting

    with sessionmaker(bind=engine)() as s:
        row = s.scalar(select(AppSetting).where(AppSetting.key == "manual_quotes"))
        old = (datetime.now(UTC) - timedelta(seconds=seconds)).isoformat()
        row.value = {"v": {k: v | {"as_of": old} for k, v in row.value["v"].items()}}
        s.commit()


def _audit_actions(engine) -> list[str]:  # type: ignore[no-untyped-def]
    from app.models import AuditLog

    with sessionmaker(bind=engine)() as s:
        return list(s.scalars(select(AuditLog.action)))


def _app_on(engine):  # type: ignore[no-untyped-def]
    """A fresh application instance bound to `engine` (a new instance on the same file = a restart)."""
    from fastapi.testclient import TestClient

    from app.database.session import get_session
    from app.main import create_app

    maker = sessionmaker(bind=engine, expire_on_commit=False)

    def override():  # type: ignore[no-untyped-def]
        with maker() as s:
            yield s

    application = create_app()
    application.dependency_overrides[get_session] = override
    client = TestClient(application)
    client.engine = engine  # type: ignore[attr-defined]
    return client


@pytest.fixture
def file_engine(tmp_path):  # type: ignore[no-untyped-def]
    import app.models  # noqa: F401
    from app.database.base import Base

    engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'gts.db'}", connect_args={"check_same_thread": False, "timeout": 30})
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


# ---------------------------------------------------------------------------------------------- 3.1 equity
def test_equity_includes_unrealized_pnl_and_risk_uses_equity(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    assert _order(c, acc, "eq-open-0001").json()["order"]["status"] == "FILLED"  # 0.1 @ 2650.3, commission 0.35
    _quote(c, "2640.0", "2640.3")
    a = _acc(c, acc["id"])
    # unrealized (2640.0 - 2650.3) * 0.1 * 100 = -103.00; balance 10000 - 0.35
    assert a["balance"] == "9999.65" and a["unrealized_pnl"] == "-103" and a["equity"] == "9896.65"
    assert a["equity_status"] == "VALID" and a["equity_problems"] == [] and a["used_margin"] == "264.02"
    _draft(c, risk_per_trade=1)
    # risk (9.58 + 0.3) * 0.1 * 100 + 0.7 = 99.50: 0.995 % of balance but 1.0054 % of equity -> rejected on equity
    r = _order(c, acc, "eq-risk-0001", stop_loss="2630.72").json()
    assert r["order"]["status"] == "REJECTED" and "RISK_PER_TRADE: 1.01%" in r["order"]["reason"]
    assert r["risk"]["equity"] == "9896.65" and r["risk"]["risk_amount"] == "99.50"


def test_stale_or_invalid_quote_gives_no_equity_and_no_order(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    _order(c, acc, "stale-open-01")
    _age_quotes(c.engine, 600)  # default freshness limit is 300 s
    a = _acc(c, acc["id"])
    assert a["equity"] is None and a["unrealized_pnl"] is None and a["equity_status"] == "UNVERIFIED"
    assert "quote is" in a["equity_problems"][0] and a["balance"] == "9999.65"
    r = _order(c, acc, "stale-new-001")
    assert r.status_code == 422 and r.json()["error"] == "STALE_QUOTE"
    pos = c.get("/api/v1/execution/positions", headers=H).json()[0]
    assert pos["unrealized_pnl"] is None
    # stale quotes never close positions
    assert c.post("/api/v1/execution/process", headers=H).json()["closed"] == 0
    # the owner may widen the freshness window explicitly
    _draft(c, quote_max_age_seconds=3600)
    assert _acc(c, acc["id"])["equity_status"] == "VALID"
    from app.services.risk_engine import check_quote

    assert check_quote({"bid": "10", "ask": "9", "event_timestamp": datetime.now(UTC).isoformat()}, 300).status == "INVALID"
    assert check_quote({"bid": "10", "ask": "11", "event_timestamp": "2026-01-01T00:00:00"}, 300).status == "INVALID"
    assert check_quote(None, 300).status == "MISSING"


# ---------------------------------------------------------------------------------------------- 3.2 drawdown
def test_drawdown_within_limit_then_breach_halts_and_owner_resume(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c, "1000")
    _draft(c, maximum_drawdown=10)
    assert _order(c, acc, "dd-open-0001", stop_loss="2600").json()["order"]["status"] == "FILLED"
    st = _state(c, acc["id"])["drawdown"]
    assert st["high_water_mark"] == "1000" and st["halted"] is False  # equity before the fill
    _quote(c, "2645.0", "2645.3")  # equity 999.65 - 53 = 946.65 -> 5.34 % below the 1000 peak: within the limit
    st = _state(c, acc["id"])["drawdown"]
    assert st["drawdown_pct"]["OVERALL"] == "5.34" and st["halted"] is False
    _quote(c, "2640.0", "2640.3")  # equity 896.65 -> 10.34 % >= 10 %: halt
    c.post("/api/v1/execution/process", headers=H)
    st = _state(c, acc["id"])["drawdown"]
    assert st["halted"] is True and st["halt_policy"] == "OVERALL" and st["halt_drawdown_pct"] == "10.34"
    assert st["halt_equity"] == "896.65" and st["halted_at"] and "OVERALL drawdown 10.34% >= limit 10%" in st["halt_reason"]
    assert "risk.drawdown.halt" in _audit_actions(c.engine)
    blocked = _order(c, acc, "dd-blocked-01")
    assert blocked.status_code == 423 and blocked.json()["error"] == "DRAWDOWN_HALT"
    notes = c.get("/api/v1/notifications", headers=H).json()
    assert any("Trading halted" in n["title"] for n in (notes["items"] if isinstance(notes, dict) else notes))
    # resume: wrong phrase, then still in breach without a reset, then accepted with an explicit HWM reset
    body = {"account_id": acc["id"], "phrase": "resume", "reset_high_water_mark": False}
    assert c.post("/api/v1/trading/risk/resume", json=body, headers=H).status_code == 422
    r = c.post("/api/v1/trading/risk/resume", json=body | {"phrase": "RESUME TRADING"}, headers=H)
    assert r.status_code == 409 and r.json()["error"] == "BREACH_STILL_ACTIVE"
    r = c.post("/api/v1/trading/risk/resume", json=body | {"phrase": "RESUME TRADING", "reset_high_water_mark": True,
                                                         "note": "accepting the loss"}, headers=H)
    assert r.status_code == 200, r.text
    d = r.json()["drawdown"]
    assert d["halted"] is False and d["high_water_mark"] == "896.65" and d["resume_note"] == "accepting the loss"
    assert "risk.drawdown.resume" in _audit_actions(c.engine)
    assert _order(c, acc, "dd-after-001", volume="0.01", stop_loss="2600").json()["order"]["status"] == "FILLED"
    again = c.post("/api/v1/trading/risk/resume", json=body | {"phrase": "RESUME TRADING"}, headers=H)
    assert again.status_code == 409 and again.json()["error"] == "NOT_HALTED"


def test_daily_and_weekly_drawdown_reset_only_with_a_new_period(db_client) -> None:  # type: ignore[no-untyped-def]
    from app.models import LedgerEntry, TradingAccount, User
    from app.services import risk_engine as R

    c = db_client
    acc = _setup(c, "1000")
    _draft(c, daily_drawdown_limit=3, weekly_drawdown_limit=6, maximum_drawdown=50)
    maker = sessionmaker(bind=c.engine, expire_on_commit=False)
    mon = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)  # a Monday
    with maker() as s:
        user = s.scalar(select(User))
        a = s.get(TradingAccount, __import__("uuid").UUID(acc["id"]))
        cfg = R.risk_config(s, user)

        def pnl(amount: str, at: datetime):  # type: ignore[no-untyped-def]
            s.add(LedgerEntry(account_id=a.id, entry_type="TRADE_PNL", amount=D(amount), currency="USD", data_source="PAPER",
                              verification="UNVERIFIED", occurred_at=at))
            s.flush()
            return R.update_drawdown(s, user, a, R.equity_snapshot(s, user, a, cfg, at), cfg, at)

        st = pnl("0", mon)
        assert st.day_start_equity == D(1000) and st.week_key == "2026-W52"
        st = pnl("-20", mon + timedelta(hours=1))  # 2 % daily: fine
        assert st.halted is False
        st = pnl("-15", mon + timedelta(hours=2))  # 3.5 % daily -> DAILY halt
        assert st.halted and st.halt_policy == "DAILY"
        with pytest.raises(R.RiskEngineError) as e:
            R.resume(s, user, a, False, None, mon + timedelta(hours=3))
        assert e.value.code == "BREACH_STILL_ACTIVE"
        tue = mon + timedelta(days=1)
        R.resume(s, user, a, False, "new day", tue)  # Tuesday: day start = 965, no daily breach, weekly 3.5 %
        st = R.get_state(s, a)
        assert st.halted is False and st.day_start_equity == D(965) and st.week_start_equity == D(1000)
        st = pnl("-30", tue + timedelta(hours=1))  # 935: daily 3.1 % and weekly 6.5 % -> halt (both reported)
        assert st.halted and "DAILY" in st.halt_reason and "WEEKLY" in st.halt_reason
        with pytest.raises(R.RiskEngineError):
            R.resume(s, user, a, False, None, tue + timedelta(days=1))  # Wednesday: weekly still breached
        R.resume(s, user, a, False, "new week", mon + timedelta(days=7))  # next Monday: new ISO week
        assert R.get_state(s, a).halted is False and R.get_state(s, a).week_key == "2026-W53"


def test_cash_flows_move_the_high_water_mark_not_the_drawdown(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c, "1000")
    _draft(c, maximum_drawdown=5)
    assert _state(c, acc["id"])["drawdown"]["high_water_mark"] == "1000"
    r = c.post(f"/api/v1/accounts/{acc['id']}/ledger", json={"entry_type": "WITHDRAWAL", "amount": "200"}, headers=H)
    assert r.status_code == 201
    st = _state(c, acc["id"])["drawdown"]
    assert st["high_water_mark"] == "800" and st["drawdown_pct"]["OVERALL"] == "0" and st["halted"] is False
    c.post(f"/api/v1/accounts/{acc['id']}/ledger", json={"entry_type": "DEPOSIT", "amount": "500"}, headers=H)
    assert _state(c, acc["id"])["drawdown"]["high_water_mark"] == "1300"


def test_restart_keeps_emergency_stop_halt_and_high_water_mark(file_engine) -> None:  # type: ignore[no-untyped-def]
    c = _app_on(file_engine)
    acc = _setup(c, "1000")
    _draft(c, maximum_drawdown=8)
    _order(c, acc, "rs-open-0001", stop_loss="2600")
    _quote(c, "2660.0", "2660.3")  # equity 999.65 + 9.7 * 0.1 * 100 = 1096.65 -> new peak
    assert _state(c, acc["id"])["drawdown"]["high_water_mark"] == "1096.65"
    _quote(c, "2649.0", "2649.3")  # equity 986.65: 10.03 % below the peak -> halt
    assert _state(c, acc["id"])["drawdown"]["halted"] is True
    c.post("/api/v1/execution/emergency/stop-new-trades", headers=H)
    c.close()

    c2 = _app_on(file_engine)  # restart: new application instance, same database file
    st = _state(c2, acc["id"])["drawdown"]
    assert st["high_water_mark"] == "1096.65" and st["halted"] is True and st["halt_policy"] == "OVERALL"
    assert c2.get("/api/v1/execution/status", headers=H).json()["emergency"]["stop_new_trades"] is True
    r = _order(c2, acc, "rs-after-0001")
    assert r.status_code == 423 and r.json()["error"] == "EMERGENCY_STOP"
    c2.post("/api/v1/execution/emergency/resume", headers=H)
    r = _order(c2, acc, "rs-after-0002")
    assert r.status_code == 423 and r.json()["error"] == "DRAWDOWN_HALT"  # emergency resume does not clear a drawdown halt
    _quote(c2, "2700.0", "2700.3")  # equity recovers above the peak: the high-water mark rises, it is never reset down
    assert _state(c2, acc["id"])["drawdown"]["high_water_mark"] == "1496.65"  # 999.65 + 49.7 * 10


# ---------------------------------------------------------------------------------------------- 3.3 / 3.4 risk
def test_per_trade_risk_includes_spread_slippage_commission_and_swap(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL | {"swap_long": "-5", "swap_short": "1.2"}, headers=H).status_code == 200
    _quote(c, "2650.0", "2650.3")
    acc = _account(c)
    _draft(c, risk_per_trade=5, slippage_buffer_ticks=10, expected_holding_nights=2)
    r = _order(c, acc, "tr-risk-0001").json()
    # (10 distance + 0.3 spread + 10 ticks * 0.01) * 0.1 * 100 = 104.00; commission 2 * 3.5 * 0.1 = 0.70;
    # swap cost 5 * 0.1 * 2 nights = 1.00 -> 105.70
    tr = r["risk"]["trade_risk"]
    assert r["risk"]["risk_amount"] == "105.70" and tr["slippage"] == "0.1" and tr["commission"] == "0.7" and tr["swap"] == "1"
    # a SELL earns the positive short swap: no swap cost
    s = _order(c, acc, "tr-risk-0002", side="SELL", stop_loss="2660").json()  # (10 + 0.3 + 0.1) * 10 + 0.7 = 104.70
    assert s["risk"]["risk_amount"] == "104.70" and s["risk"]["trade_risk"]["swap"] == "0"


def test_aggregate_risk_uses_each_positions_own_spec_and_currency(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    ir = {"account_currency": "IRR", "tick_value_currency": "IRR", "unit": "GRAM", "contract_size": "1", "tick_size": "1000",
          "tick_value": "1000", "min_volume": "1", "volume_step": "1", "max_volume": "1000", "leverage": "1", "spread": "10000",
          "commission_per_lot_side": "0"}
    assert c.put("/api/v1/instruments/IR-GOLD18/spec", json=ir, headers=H).status_code == 200
    _quote(c, "61000000", "61010000", "IR-GOLD18")
    no_fx = _order(c, acc, "agg-ir-00001", symbol="IR-GOLD18", volume="10", stop_loss="60010000")
    assert no_fx.status_code == 422 and no_fx.json()["error"] == "CURRENCY_CONVERSION_REQUIRED"
    assert c.put("/api/v1/fx-rates", json={"base": "USD", "quote": "IRR", "rate": "1000000", "source": "owner test rate"},
                 headers=H).status_code == 200
    a = _order(c, acc, "agg-xau-0001").json()  # risk 103.70
    b = _order(c, acc, "agg-ir-00002", symbol="IR-GOLD18", volume="10", stop_loss="60010000").json()
    # (1,000,000 + 10,000 spread) IRR * 10 g * (1 IRR/tick / 1000) ... = 10,100,000 IRR = 10.10 USD at 1 USD = 1,000,000 IRR
    assert a["risk"]["risk_amount"] == "103.70" and b["risk"]["risk_amount"] == "10.10"
    assert b["risk"]["margin_required"] == "610.10"  # 10 g * 61,010,000 IRR / leverage 1, in USD
    _draft(c, aggregate_risk_limit=5)
    ok = _order(c, acc, "agg-new-0001", volume="0.05", stop_loss="2645.3").json()  # (5 + 0.3) * 5 + 0.35 = 26.85
    # aggregate = 26.85 + 103.70 (XAUUSD spec) + 10.10 (IR-GOLD18 spec, converted) = 140.65
    assert ok["order"]["status"] == "FILLED" and ok["risk"]["aggregate_risk"] == "140.65"
    _draft(c, aggregate_risk_limit=1.6)
    # open: 103.70 + 10.10 + 26.85 = 140.65; new 26.85 -> 167.50 of equity ~9996 = 1.68 % > 1.6 %
    rej = _order(c, acc, "agg-new-0002", volume="0.05", stop_loss="2645.3").json()
    assert rej["order"]["status"] == "REJECTED" and "AGGREGATE_RISK: 1.68%" in rej["order"]["reason"]


def test_multi_currency_account_converts_risk_margin_and_commission(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=H).status_code == 200
    _quote(c, "2650.0", "2650.3")
    eur = _account(c, "10000", "EUR")
    r = _order(c, eur, "fx-eur-00001")
    assert r.status_code == 422 and r.json()["error"] == "CURRENCY_CONVERSION_REQUIRED"
    c.put("/api/v1/fx-rates", json={"base": "USD", "quote": "EUR", "rate": "0.9", "source": "owner test rate"}, headers=H)
    r = _order(c, eur, "fx-eur-00002").json()
    assert r["order"]["status"] == "FILLED"
    assert r["risk"]["risk_amount"] == "93.33"  # 103.70 USD * 0.9
    assert r["risk"]["margin_required"] == "238.53"  # 0.1 * 100 * 2650.3 / 100 * 0.9
    led = [e for e in c.get(f"/api/v1/ledger?account_id={eur['id']}", headers=H).json() if e["entry_type"] == "COMMISSION"]
    assert led[0]["amount"] == "-0.315" and led[0]["currency"] == "EUR"
    _quote(c, "2660.0", "2660.3")
    a = _acc(c, eur["id"])
    assert a["unrealized_pnl"] == "87.3"  # (2660.0 - 2650.3) * 0.1 * 100 * 0.9


# ---------------------------------------------------------------------------------------------- 3.5 margin / volume
def test_insufficient_and_incomplete_margin_are_rejected(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c, "100")
    r = _order(c, acc, "mg-short-001").json()  # margin 265.03 > free margin 100
    assert r["order"]["status"] == "REJECTED" and "INSUFFICIENT_MARGIN: required 265.03 > free margin 100.00" in r["order"]["reason"]
    assert c.put("/api/v1/instruments/XAUUSD/spec", json={k: v for k, v in SPEC.items() if k != "leverage"}, headers=H).status_code == 200
    r = _order(c, acc, "mg-incomp-01", volume="0.01").json()
    assert r["order"]["status"] == "REJECTED" and "MARGIN_INCOMPLETE" in r["order"]["reason"] and "leverage|margin_rate" in r["order"]["reason"]


def test_volume_above_max_or_below_min_is_refused_never_adjusted(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c, "100000000")
    big = _order(c, acc, "vol-big-0001", volume="60")
    assert big.status_code == 422 and big.json()["error"] == "ABOVE_MAX_VOLUME"
    small = _order(c, acc, "vol-small-01", volume="0.001")
    assert small.status_code == 422 and small.json()["error"] == "BELOW_MIN_VOLUME" and "never upsized" in small.json()["detail"]
    step = _order(c, acc, "vol-step-001", volume="0.015")
    assert step.status_code == 422 and step.json()["error"] == "BAD_VOLUME_STEP"
    assert c.get("/api/v1/execution/orders", headers=H).json() == []  # nothing stored, nothing resized


def test_no_stop_loss_under_mandatory_stop_policy(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    _draft(c, require_stop_loss=True)
    r = _order(c, acc, "nosl-000001", stop_loss=None).json()
    assert r["order"]["status"] == "REJECTED" and "NO_STOP_LOSS" in r["order"]["reason"]
    assert _order(c, acc, "nosl-000002").json()["order"]["status"] == "FILLED"
    assert c.get("/api/v1/trading/risk", headers=H).json()["require_stop_loss"] is True


# ---------------------------------------------------------------------------------------------- 3.6 pending
def test_pending_order_is_revalidated_at_activation(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    lim = _order(c, acc, "pend-risk-01", order_type="LIMIT", price="2640", stop_loss="2630", take_profit="2660").json()
    assert lim["order"]["status"] == "PENDING"
    _draft(c, risk_per_trade="0.5")  # policy tightened after the order was accepted
    _quote(c, "2639.7", "2640.0")
    res = c.post("/api/v1/execution/process", headers=H).json()
    assert res["filled"] == 0 and res["rejected"] == 1
    o = next(x for x in c.get("/api/v1/execution/orders", headers=H).json() if x["id"] == lim["order"]["id"])
    # (10 + 0.3) * 0.1 * 100 + 0.7 = 103.70 = 1.04 % of 9999.99 equity > 0.5 %
    assert o["status"] == "REJECTED" and o["reason"].startswith("PENDING_REVALIDATION") and "RISK_PER_TRADE: 1.04%" in o["reason"]
    assert "order.pending.rejected" in _audit_actions(c.engine)
    assert c.get("/api/v1/execution/positions", headers=H).json() == []


def test_pending_order_respects_emergency_stale_quote_and_max_positions(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    p1 = _order(c, acc, "pend-many-01", order_type="LIMIT", price="2640", stop_loss="2630").json()["order"]
    _quote(c, "2639.7", "2640.0")
    c.post("/api/v1/execution/emergency/stop-new-trades", headers=H)
    assert c.post("/api/v1/execution/process", headers=H).json()["filled"] == 0  # emergency: stays PENDING
    c.post("/api/v1/execution/emergency/resume", headers=H)
    _age_quotes(c.engine, 900)
    assert c.post("/api/v1/execution/process", headers=H).json()["filled"] == 0  # stale quote: nothing fills
    _quote(c, "2650.0", "2650.3")
    assert _order(c, acc, "pend-open-01", stop_loss="2600").json()["order"]["status"] == "FILLED"
    _draft(c, maximum_positions=1)
    _quote(c, "2639.7", "2640.0")
    assert c.post("/api/v1/execution/process", headers=H).json()["rejected"] == 1
    o = next(x for x in c.get("/api/v1/execution/orders", headers=H).json() if x["id"] == p1["id"])
    assert "MAX_POSITIONS: 1 open, limit 1" in o["reason"]


def test_pending_is_cancelled_when_account_is_halted(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c, "1000")
    _draft(c, maximum_drawdown=5)
    _order(c, acc, "halt-open-01", stop_loss="2600")
    lim = _order(c, acc, "halt-pend-01", volume="0.01", order_type="LIMIT", price="2630", stop_loss="2620").json()["order"]
    assert lim["status"] == "PENDING"
    _quote(c, "2629.7", "2630.0")  # equity 999.65 - 203 = 796.65: 20 % drawdown -> halt; limit price reached
    res = c.post("/api/v1/execution/process", headers=H).json()
    assert res["cancelled"] == 1 and res["filled"] == 0
    o = next(x for x in c.get("/api/v1/execution/orders", headers=H).json() if x["id"] == lim["id"])
    assert o["status"] == "CANCELLED" and o["reason"].startswith("DRAWDOWN_HALT")


def test_cancel_after_fill_is_refused(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    acc = _setup(c)
    lim = _order(c, acc, "cxl-pend-001", order_type="LIMIT", price="2640", stop_loss="2630").json()["order"]
    _quote(c, "2639.7", "2640.0")
    assert c.post("/api/v1/execution/process", headers=H).json()["filled"] == 1
    r = c.post(f"/api/v1/execution/orders/{lim['id']}/cancel", headers=H)
    assert r.status_code == 409 and "FILLED" in r.json()["detail"]


# ---------------------------------------------------------------------------------------------- 3.7 concurrency
def _concurrency_engine(kind: str, tmp_path):  # type: ignore[no-untyped-def]
    import app.models  # noqa: F401
    from app.database.base import Base

    if kind == "sqlite":
        engine = create_engine(f"sqlite+pysqlite:///{tmp_path / 'c.db'}", connect_args={"check_same_thread": False, "timeout": 30})
        Base.metadata.create_all(engine)
        return engine
    url = os.environ.get("GTS_TEST_PG_URL")
    if not url:
        pytest.skip("GTS_TEST_PG_URL not set (PostgreSQL tests run in CI)")
    from sqlalchemy import inspect, text

    engine = create_engine(url, future=True, pool_size=12, max_overflow=4)
    tables = [t for t in inspect(engine).get_table_names() if t != "alembic_version"]
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE " + ", ".join(f'"{t}"' for t in tables) + " RESTART IDENTITY CASCADE"))
    return engine


def _run_threads(n: int, fn) -> list:  # type: ignore[no-untyped-def]
    out: list = [None] * n
    barrier = threading.Barrier(n)

    def work(i: int) -> None:
        barrier.wait()
        try:
            out[i] = fn(i)
        except Exception as exc:  # noqa: BLE001 - collected and asserted below
            out[i] = exc

    ts = [threading.Thread(target=work, args=(i,)) for i in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(60)
    return out


@pytest.mark.parametrize("kind", ["sqlite", pytest.param("postgres", marks=pytest.mark.postgres)])
def test_concurrent_orders_idempotency_max_positions_and_single_fill(kind, tmp_path) -> None:  # type: ignore[no-untyped-def]
    from uuid import UUID

    from app.models import Order, Position, User
    from app.services import trading as T

    engine = _concurrency_engine(kind, tmp_path)
    c = _app_on(engine)
    acc = _setup(c, "100000")
    maker = sessionmaker(bind=engine, expire_on_commit=False)
    with maker() as s:
        uid = s.scalar(select(User.id))

    def place(key: str, **kw):  # type: ignore[no-untyped-def]
        def go(_i: int):  # type: ignore[no-untyped-def]
            with maker() as s:
                user = s.get(User, uid)
                req = T.OrderRequest(account_id=UUID(acc["id"]), symbol="XAUUSD", side="BUY", order_type=kw.get("order_type", "MARKET"),
                                     volume=D("0.01"), idempotency_key=key if key else f"conc-{_i:04d}-{kw.get('tag', '')}",
                                     price=kw.get("price"), stop_loss=D("2640"))
                try:
                    return T.place_order(s, user, req)
                except T.TradingError as e:
                    s.rollback()
                    return e
        return go

    # 1) eight identical requests at once: one order, seven replays, no error
    res = _run_threads(8, place("same-key-0001"))
    assert all(isinstance(r, dict) for r in res), res
    assert sum(1 for r in res if r.get("idempotent_replay")) == 7
    with maker() as s:
        assert s.scalar(select(func.count()).select_from(Order).where(Order.idempotency_key == "same-key-0001")) == 1
        assert s.scalar(select(func.count()).select_from(Position)) == 1
    # 2) max positions under concurrency: limit 3 (one already open) -> exactly 2 more fill
    _draft(c, maximum_positions=3)
    res = _run_threads(6, place("", tag="mp"))
    assert all(isinstance(r, dict) for r in res), res
    statuses = sorted(r["order"]["status"] for r in res)
    assert statuses.count("FILLED") == 2 and statuses.count("REJECTED") == 4
    with maker() as s:
        assert s.scalar(select(func.count()).select_from(Position).where(Position.status == "OPEN")) == 3
    # 3) one pending order, four concurrent market passes: a single fill
    _draft(c, maximum_positions=10)
    pend = place("pend-conc-001", order_type="LIMIT", price=D("2645"))(0)
    assert pend["order"]["status"] == "PENDING"
    _quote(c, "2644.7", "2645.0")

    def proc(_i: int):  # type: ignore[no-untyped-def]
        with maker() as s:
            return T.process_market(s, s.get(User, uid))

    res = _run_threads(4, proc)
    assert all(isinstance(r, dict) for r in res), res
    assert sum(r["filled"] for r in res) == 1
    with maker() as s:
        o = s.get(Order, UUID(pend["order"]["id"]))
        assert o.status == "FILLED"
        assert s.scalar(select(func.count()).select_from(Position).where(Position.id == o.position_id)) == 1
    c.close()
    engine.dispose()


def test_paper_loop_processes_stop_loss_without_any_page(file_engine, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.services import paper_loop

    c = _app_on(file_engine)
    acc = _setup(c)
    _order(c, acc, "loop-open-01")  # stop 2640.3
    _quote(c, "2640.0", "2640.3")
    monkeypatch.setattr(paper_loop, "get_engine", lambda: file_engine)
    totals = paper_loop.run_once()
    assert totals["closed"] == 1 and totals["users"] == 1
    closed = c.get("/api/v1/execution/positions?status=CLOSED", headers=H).json()
    assert closed[0]["close_reason"] == "STOP_LOSS" and closed[0]["account_id"] == acc["id"]


def test_migration_0006_on_sqlite_upgrade_downgrade(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import sqlite3

    from alembic import command
    from alembic.config import Config

    from app.core.config import get_settings

    db = tmp_path / "m6.db"
    cfg = Config("alembic.ini")
    old = os.environ.get("GTS_DATABASE_URL")
    os.environ["GTS_DATABASE_URL"] = f"sqlite:///{db}"
    get_settings.cache_clear()
    try:
        command.upgrade(cfg, "head")
        con = sqlite3.connect(db)
        cols = {r[1] for r in con.execute("pragma table_info(risk_configurations)")}
        assert {"daily_drawdown_limit", "weekly_drawdown_limit", "require_stop_loss", "slippage_buffer_ticks",
                "expected_holding_nights", "quote_max_age_seconds"} <= cols
        assert {"swap_long", "swap_short"} <= {r[1] for r in con.execute("pragma table_info(contract_specs)")}
        assert "lock_version" in {r[1] for r in con.execute("pragma table_info(trading_accounts)")}
        assert "high_water_mark" in {r[1] for r in con.execute("pragma table_info(account_risk_states)")}
        uniq = [r for r in con.execute("pragma index_list(orders)") if r[2] == 1]
        assert any("idempotency_key" in [x[2] for x in con.execute(f"pragma index_info('{r[1]}')")] for r in uniq)
        con.close()
        command.downgrade(cfg, "0005_v1_trading_core")
        con = sqlite3.connect(db)
        assert "account_risk_states" not in {r[0] for r in con.execute("select name from sqlite_master")}
        con.close()
        command.upgrade(cfg, "head")
    finally:
        if old is None:
            os.environ.pop("GTS_DATABASE_URL", None)
        else:
            os.environ["GTS_DATABASE_URL"] = old
        get_settings.cache_clear()


def test_live_stays_locked_with_the_new_engine(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    _setup(c)
    live = c.post("/api/v1/accounts", json={"alias": "Real", "account_type": "MT5_LIVE", "currency": "USD"}, headers=H).json()
    r = _order(c, live, "live-inc1-01")
    assert r.status_code == 423 and r.json()["error"] == "LIVE_LOCKED"
    assert c.get("/api/v1/trading/risk/state", headers=H).json()[0]["alias"].startswith("Paper")  # live accounts not processed


def test_size_calculator_margin_uses_quote_currency_fx(db_client) -> None:  # type: ignore[no-untyped-def]
    """R14: margin notional is in the instrument's quote currency (IRR for IR-GOLD18), not the tick-value currency."""
    c = db_client
    spec = {"account_currency": "USD", "tick_value_currency": "USD", "unit": "GRAM", "contract_size": "1", "tick_size": "1000",
            "tick_value": "0.001", "min_volume": "1", "volume_step": "1", "max_volume": "1000", "leverage": "1"}
    assert c.put("/api/v1/instruments/IR-GOLD18/spec", json=spec, headers=H).status_code == 200
    body = {"equity": "1000", "entry": "61000000", "stop": "60000000", "risk_pct": "1"}
    r = c.post("/api/v1/instruments/IR-GOLD18/position-size", json=body, headers=H).json()
    # risk per gram = 1,000,000 * 0.001 / 1000 = 1 USD -> 10 g; margin needs IRR->USD, which is not saved
    assert r["volume"] == "10" and r["margin_required"] is None and any("quote currency" in x for x in r["reasons"])
    c.put("/api/v1/fx-rates", json={"base": "USD", "quote": "IRR", "rate": "1000000", "source": "owner test rate"}, headers=H)
    r = c.post("/api/v1/instruments/IR-GOLD18/position-size", json=body, headers=H).json()
    assert r["status"] == "OK" and r["margin_required"] == "610"  # 10 g * 61,000,000 IRR / 1,000,000
