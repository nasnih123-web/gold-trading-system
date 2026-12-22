"""Increment 6 - forward testing (mission section 8).

XAUUSD spec (tests.test_phase1_api.SPEC): contract 100, tick 0.01, tick value 1 USD -> 100 USD per 1.0 price move per
lot; commission 3.5 per lot per side. Market data in these tests is DEMO (synthetic dataset) or FIXTURE (ticks written
by the test) and is labelled as such by the engine; nothing here is real market data.
"""

from __future__ import annotations

import os
import tempfile
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import sessionmaker

from app.modules.forward.metrics import ClosedTrade, report
from tests.test_phase1_api import SPEC, H

D = Decimal
FULL = SPEC | {"confirm_verified": True, "source": "MT5 spec"}
T0 = datetime(2026, 1, 5, tzinfo=UTC)


# ---------------------------------------------------------------------------------------------- metrics (hand computed)
def test_metrics_match_hand_computed_example() -> None:
    # 5 trades, initial equity 10 000, each 1 hour long, observed period 10 hours.
    pnls = [D(100), D(-50), D(200), D(-50), D(-25)]
    eq, trades = D(10000), []
    for i, p in enumerate(pnls):
        trades.append(ClosedTrade(p, eq, T0 + timedelta(hours=2 * i), T0 + timedelta(hours=2 * i + 1), slippage=D("0.1"),
                                  commission=D(7), swap=D(-1), spread_cost=D(3)))
        eq += p
    m = report(trades, D(10000), T0, T0 + timedelta(hours=10))
    assert m["trade_count"] == 5
    assert m["win_rate"] == 0.4  # 2 wins / 5
    assert m["profit_factor"] == pytest.approx(300 / 125)  # (100+200) / (50+50+25) = 2.4
    assert m["expectancy"] == "35.00"  # 175 / 5
    assert m["net_profit"] == "175.00"
    assert m["average_win"] == "150.00" and m["average_loss"] == "-41.67"  # -125/3
    # equity: 10000 10100 10050 10250 10200 10175 -> worst fall 10250 -> 10175 = 75 (0.7317 %)
    assert m["max_drawdown_amount"] == "75.00"
    assert m["max_drawdown"] == pytest.approx(75 / 10250)
    assert m["max_consecutive_losses"] == 2
    assert m["exposure"] == 0.5  # 5 h in the market / 10 h
    assert m["average_slippage"] == "0.10000"
    assert m["total_commission"] == "35.00" and m["total_swap"] == "-5.00" and m["total_spread_cost"] == "15.00"
    assert m["total_costs"] == "55.00"  # 35 commission + 5 swap paid + 15 spread
    assert m["final_equity"] == "10175.00"
    # per-trade returns r = pnl / equity before
    r = [100 / 10000, -50 / 10100, 200 / 10050, -50 / 10250, -25 / 10200]
    mean = sum(r) / 5
    sd = (sum((x - mean) ** 2 for x in r) / 4) ** 0.5
    dd = (sum(min(x, 0) ** 2 for x in r) / 5) ** 0.5
    assert m["sharpe_per_trade"] == pytest.approx(round(mean / sd, 4))
    assert m["sortino_per_trade"] == pytest.approx(round(mean / dd, 4))
    assert any("anecdotal" in w for w in m["warnings"])  # 5 < 30


def test_metrics_edge_cases() -> None:
    empty = report([], D(1000), None, None)
    assert empty["trade_count"] == 0 and empty["win_rate"] is None and empty["profit_factor"] is None
    assert empty["sharpe_per_trade"] is None and "No closed trades" in empty["warnings"][0]
    one = report([ClosedTrade(D(10), D(1000), T0, T0 + timedelta(hours=1))], D(1000), T0, T0 + timedelta(hours=2))
    assert one["profit_factor"] is None  # no loss: undefined, not infinite
    assert one["sharpe_per_trade"] is None and one["sortino_per_trade"] is None  # n < 2
    wins = [ClosedTrade(D(10), D(1000), T0, T0 + timedelta(hours=1)), ClosedTrade(D(20), D(1010), T0, T0 + timedelta(hours=1))]
    assert report(wins, D(1000), T0, T0 + timedelta(hours=1))["sortino_per_trade"] is None  # no downside
    mid = [ClosedTrade(D(1), D(1000), T0, T0 + timedelta(minutes=1))] * 50
    assert "not statistically significant" in report(mid, D(1000), T0, T0 + timedelta(days=1))["warnings"][0]


# ---------------------------------------------------------------------------------------------- helpers
def _ema_version(c) -> str:  # type: ignore[no-untyped-def]
    return next(r["version_id"] for r in c.get("/api/v1/strategies", headers=H).json() if r["name"] == "EMA Trend Cross")


def _demo_dataset(c, bars=600, tf="H1"):  # type: ignore[no-untyped-def]
    r = c.post("/api/v1/datasets/demo", json={"symbol": "XAUUSD", "timeframe": tf, "bars": bars}, headers=H)
    assert r.status_code in (200, 201), r.text
    return r.json()


def _replay(c, ds, version=None, **kw):  # type: ignore[no-untyped-def]
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=H).status_code == 200
    body = {"mode": "REPLAY", "strategy_version_id": version or _ema_version(c), "symbol": "XAUUSD", "timeframe": ds["timeframe"],
            "volume": "0.1", "dataset_id": ds["id"], "spread": "0.3", "slippage": "0.05", "initial_balance": "10000"} | kw
    r = c.post("/api/v1/forward/runs", json=body, headers=H)
    assert r.status_code == 201, r.text
    run = r.json()
    assert c.post(f"/api/v1/forward/runs/{run['id']}/start", headers=H).status_code == 200
    return run


def _step(c, rid, n=100_000):  # type: ignore[no-untyped-def]
    r = c.post(f"/api/v1/forward/runs/{rid}/step?max_bars={n}", headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def _strip(trades):  # type: ignore[no-untyped-def]
    drop = ("id", "order_id", "position_id", "entry_decision_id", "exit_decision_id")
    return [{k: v for k, v in t.items() if k not in drop} for t in trades]


def _decisions(c, rid):  # type: ignore[no-untyped-def]
    return c.get(f"/api/v1/forward/runs/{rid}/decisions?limit=2000", headers=H).json()["decisions"]


# ---------------------------------------------------------------------------------------------- replay
def test_replay_end_to_end_labelled_traceable_and_through_risk_engine(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = _demo_dataset(c, 600)
    run = _replay(c, ds)
    assert run["label"].startswith("REPLAY") and run["data_class"] == "DEMO" and run["engine_version"] == "forward-engine/1.0.0"
    assert len(run["strategy_definition_sha256"]) == 64 and len(run["config_sha256"]) == 64
    s = _step(c, run["id"])
    assert s["step"]["processed"] == 600 and s["run"]["status"] == "COMPLETED"
    rep = c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()
    assert rep["run"]["decisions"] == 600 and rep["chain"]["valid"] is True
    trades = rep["trades"]
    assert trades and all(t["status"] == "CLOSED" for t in trades)
    assert any("REPLAY" in w for w in rep["metrics"]["warnings"]) and any("DEMO" in w for w in rep["metrics"]["warnings"])
    decs = _decisions(c, run["id"])
    assert [d["seq"] for d in decs] == list(range(1, 601))
    by_id = {d["id"]: d for d in decs}
    for t in trades:
        ed = by_id[t["entry_decision_id"]]
        assert ed["outcome"] == "EXECUTED" and ed["action"] in ("ENTER_LONG", "ENTER_SHORT")
        # executed at the NEXT bar's open = the moment the signal bar's data was complete (never before)
        assert ed["executed_at"] == ed["data_timestamp"] == t["entry_time"]
        assert t["entry_spread"] == "0.3" and t["entry_slippage"] == "0.05"
        # BUY fills at open + half spread + slippage
        nxt = next(d for d in decs if d["bar_time"] == ed["data_timestamp"])
        sign = 1 if t["side"] == "BUY" else -1
        assert D(t["entry_price"]) == D(nxt["bar"]["o"]) + sign * (D("0.15") + D("0.05"))
        assert D(t["commission"]) == D("0.70")  # 3.5 x 0.1 lot x 2 sides
    # every trade is a real paper order on the sandboxed replay account (normal order path, idempotency key per decision)
    from app.models import ForwardTrade, LedgerEntry, Order, TradingAccount

    with sessionmaker(bind=c.engine)() as db:
        acc = db.get(TradingAccount, __import__("uuid").UUID(run["account_id"]))
        assert acc.broker == "REPLAY" and acc.account_type == "PAPER"
        orders = list(db.scalars(select(Order).where(Order.account_id == acc.id)))
        assert len(orders) == len(trades) and all(o.mode == "PAPER" and o.idempotency_key.startswith(f"fwd:{run['id']}:")
                                                  for o in orders)
        bal = db.scalar(select(func.sum(LedgerEntry.amount)).where(LedgerEntry.account_id == acc.id))
        net = sum(D(str(t.net_pnl)) for t in db.scalars(select(ForwardTrade)))
        assert D(str(bal)) == D(10000) + net  # forward results reconcile with the paper ledger to the cent
    assert rep["metrics"]["net_profit"] == str(net.quantize(D("0.01")))


def test_replay_trades_match_the_backtest_engine_on_the_same_data(db_client) -> None:  # type: ignore[no-untyped-def]
    """Same interpreter, same next-open fills, same stop-first rule: the replay reproduces the backtest's trades."""
    c = db_client
    ds = _demo_dataset(c, 800)
    run = _replay(c, ds)
    _step(c, run["id"])
    fwd = c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()["trades"]
    bt = c.post("/api/v1/backtests", json={"strategy_version_id": _ema_version(c), "symbol": "XAUUSD", "timeframe": "H1",
                                            "data_source": "DATASET", "dataset_id": ds["id"], "contract_size": "100",
                                            "spread": "0.3", "slippage": "0.05", "commission_per_lot": "3.5", "volume_lots": "0.1",
                                            "monte_carlo_runs": 0, "initial_capital": "10000"}, headers=H)
    assert bt.status_code in (200, 201), bt.text
    btt = bt.json()["summary"]["trades"] if "summary" in bt.json() else bt.json()["trades"]
    n = min(len(fwd), len(btt)) - 1  # the backtest may leave the last position open / closed differently at the end
    assert n >= 3
    for f, b in zip(fwd[:n], btt[:n], strict=True):
        assert f["side"] == b["direction"] and f["entry_time"] == b["entry_time"]
        assert D(f["entry_price"]) == D(b["entry_price"]) and D(f["exit_price"]) == D(b["exit_price"])
        assert D(f["net_pnl"]) == D(b["pnl"])


def test_no_lookahead_decisions_do_not_change_when_future_bars_are_removed(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    full = _demo_dataset(c, 500)
    candles = c.get(f"/api/v1/datasets/{full['id']}/candles?limit=5000", headers=H).json()["candles"]
    cut = 320
    csv = "time,open,high,low,close\n" + "\n".join(f"{k['t'][:16].replace('T', ' ')},{k['o']},{k['h']},{k['l']},{k['c']}"
                                                    for k in candles[:cut])
    r = c.post("/api/v1/datasets", json={"symbol": "XAUUSD", "timeframe": "H1", "source_label": "truncated copy", "csv": csv,
                                         "data_class": "FIXTURE"}, headers=H)
    assert r.status_code == 201, r.text
    part = r.json()
    a, b = _replay(c, full), _replay(c, part)
    _step(c, a["id"])
    _step(c, b["id"])
    da, db_ = _decisions(c, a["id"]), _decisions(c, b["id"])
    assert len(db_) == cut
    for x, y in zip(da[: cut - 1], db_[: cut - 1], strict=True):  # the last truncated bar cannot execute (dataset ended)
        assert (x["bar_time"], x["action"], x["reference_price"], x["reasons"]) == (y["bar_time"], y["action"],
                                                                                   y["reference_price"], y["reasons"])
    for d in da:
        if d["executed_at"]:
            assert d["executed_at"] >= d["data_timestamp"]  # nothing executes before the bar it was decided on closed


def test_restart_resumes_from_cursor_without_duplicates(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = _demo_dataset(c, 400)
    one = _replay(c, ds)
    _step(c, one["id"])
    ref = c.get(f"/api/v1/forward/runs/{one['id']}", headers=H).json()
    two = _replay(c, ds)
    # many small steps with stop / start in between (a restarted desktop app does exactly this)
    for i in range(22):  # 22 x 17 = 374 of 400 bars
        _step(c, two["id"], 17)
        if i % 4 == 0:
            assert c.post(f"/api/v1/forward/runs/{two['id']}/stop", headers=H).status_code == 200
            assert _step(c, two["id"])["step"]["processed"] == 0  # a stopped run does nothing
            assert c.post(f"/api/v1/forward/runs/{two['id']}/start", headers=H).status_code == 200
    _step(c, two["id"])
    got = c.get(f"/api/v1/forward/runs/{two['id']}", headers=H).json()
    assert got["run"]["status"] == "COMPLETED" and got["run"]["decisions"] == 400
    assert _strip(got["trades"]) == _strip(ref["trades"])
    assert got["metrics"] == ref["metrics"]
    assert _step(c, two["id"])["step"]["processed"] == 0  # finished: re-stepping records nothing


def test_crash_between_order_and_trade_record_replays_the_same_order(db_client) -> None:  # type: ignore[no-untyped-def]
    from app.models import ForwardTrade, Order
    from app.services import forward as F

    c = db_client
    ds = _demo_dataset(c, 400)
    run = _replay(c, ds)
    calls = {"n": 0}

    def boom() -> None:
        calls["n"] += 1
        if calls["n"] == 2:  # crash right after the 2nd paper order was committed
            raise RuntimeError("simulated crash")

    F._after_order_hook = boom
    try:
        with pytest.raises(RuntimeError):
            c.post(f"/api/v1/forward/runs/{run['id']}/step", headers=H)
    finally:
        F._after_order_hook = None
    _step(c, run["id"])
    with sessionmaker(bind=c.engine)() as db:
        keys = list(db.scalars(select(Order.idempotency_key).where(Order.idempotency_key.like(f"fwd:{run['id']}:%"))))
        assert len(keys) == len(set(keys))
        n_trades = db.scalar(select(func.count()).select_from(ForwardTrade))
        assert len(keys) == n_trades  # the crashed order was re-used, not duplicated
    ref = _replay(c, ds)
    _step(c, ref["id"])
    a = c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()
    b = c.get(f"/api/v1/forward/runs/{ref['id']}", headers=H).json()
    assert _strip(a["trades"]) == _strip(b["trades"])


def test_duplicate_decision_for_the_same_bar_is_refused_by_the_database(db_client) -> None:  # type: ignore[no-untyped-def]
    from sqlalchemy.exc import IntegrityError

    c = db_client
    ds = _demo_dataset(c, 120)
    run = _replay(c, ds)
    _step(c, run["id"], 5)
    from app.models import ForwardDecision

    with sessionmaker(bind=c.engine)() as db:
        row = db.scalars(select(ForwardDecision).where(ForwardDecision.seq == 1)).one()
        cols = {k: getattr(row, k) for k in ForwardDecision.__table__.columns.keys() if k != "id"}
        db.add(ForwardDecision(**(cols | {"seq": 999})))  # same run, same bar
        with pytest.raises(IntegrityError):
            db.flush()


def test_concurrent_steps_do_not_duplicate_decisions_or_orders() -> None:
    """Two threads step the same run at once on a file database (separate sessions, as two workers would)."""
    import app.models  # noqa: F401
    from app.database.base import Base
    from app.models import ForwardDecision, ForwardRun, ForwardTrade, Order, User
    from app.services import forward as F

    path = os.path.join(tempfile.mkdtemp(), "fwd.db")
    eng = create_engine(f"sqlite+pysqlite:///{path}", connect_args={"check_same_thread": False, "timeout": 30})
    Base.metadata.create_all(eng)
    from fastapi.testclient import TestClient

    from app.database.session import get_session
    from app.main import create_app

    maker = sessionmaker(bind=eng, expire_on_commit=False)

    def override():  # type: ignore[no-untyped-def]
        with maker() as s:
            yield s

    application = create_app()
    application.dependency_overrides[get_session] = override
    c = TestClient(application)
    ds = _demo_dataset(c, 300)
    run = _replay(c, ds)
    errors: list[BaseException] = []

    def worker() -> None:
        try:
            for _ in range(20):
                with maker() as db:
                    r = db.get(ForwardRun, __import__("uuid").UUID(run["id"]))
                    u = db.get(User, r.user_id)
                    F.step(db, u, r, 25)
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    ts = [threading.Thread(target=worker) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors
    with maker() as db:
        bars = list(db.scalars(select(ForwardDecision.bar_time).where(ForwardDecision.run_id == __import__("uuid").UUID(run["id"]))))
        assert len(bars) == len(set(bars)) == 300
        orders = db.scalar(select(func.count()).select_from(Order))
        assert orders == db.scalar(select(func.count()).select_from(ForwardTrade))
    assert c.get(f"/api/v1/forward/runs/{run['id']}/verify", headers=H).json()["valid"] is True


def test_tampering_is_detected_and_definition_change_stops_the_run(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = _demo_dataset(c, 200)
    run = _replay(c, ds)
    _step(c, run["id"], 50)
    assert c.get(f"/api/v1/forward/runs/{run['id']}/verify", headers=H).json()["valid"] is True
    with c.engine.begin() as conn:
        conn.execute(text("UPDATE forward_decisions SET action = 'ENTER_LONG' WHERE seq = 10"))
    v = c.get(f"/api/v1/forward/runs/{run['id']}/verify", headers=H).json()
    assert v["valid"] is False and v["broken_at_seq"] == 10
    with c.engine.begin() as conn:
        conn.execute(text("UPDATE strategy_versions SET definition = :d WHERE id = :i"),
                      {"d": '{"stop_loss": {"type": "points", "value": 1}}', "i": run["strategy_version_id"].replace("-", "")})
    r = c.post(f"/api/v1/forward/runs/{run['id']}/step", headers=H)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "STRATEGY_CHANGED"
    assert c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()["run"]["status"] == "ERROR"


def test_replay_account_is_sandboxed(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = _demo_dataset(c, 120)
    run = _replay(c, ds)
    c.put("/api/v1/market/quotes/XAUUSD", json={"bid": "2650", "ask": "2650.3", "source": "test"}, headers=H)
    r = c.post("/api/v1/execution/orders", json={"account_id": run["account_id"], "symbol": "XAUUSD", "side": "BUY", "volume": "0.1",
                                                 "stop_loss": "2640", "idempotency_key": "manual-on-replay"}, headers=H)
    assert r.status_code == 409 and "replay" in r.text.lower()


def test_validation_and_compare_side_by_side(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    ds = _demo_dataset(c, 500)
    ver = _ema_version(c)
    base = {"mode": "REPLAY", "strategy_version_id": ver, "symbol": "XAUUSD", "timeframe": "H4", "volume": "0.1",
            "dataset_id": ds["id"], "spread": "0.3"}
    assert c.post("/api/v1/forward/runs", json=base, headers=H).json()["detail"]["code"] == "DATASET_MISMATCH"
    assert c.post("/api/v1/forward/runs", json=base | {"timeframe": "H1", "volume": "0"}, headers=H).status_code == 422
    assert c.post("/api/v1/forward/runs", json=base | {"timeframe": "H1", "mode": "LIVE", "provider_id": "x"},
                  headers=H).json()["detail"]["code"] == "PAPER_ACCOUNT_REQUIRED"
    run = _replay(c, ds)
    _step(c, run["id"])
    bt = c.post("/api/v1/backtests", json={"strategy_version_id": ver, "symbol": "XAUUSD", "timeframe": "H1", "data_source": "DATASET",
                                            "dataset_id": ds["id"], "contract_size": "100", "spread": "0.3", "monte_carlo_runs": 0},
                headers=H).json()
    cmp = c.get(f"/api/v1/forward/runs/{run['id']}/compare?backtest_id={bt['id']}", headers=H).json()
    assert {r["metric"] for r in cmp["rows"]} >= {"win_rate", "profit_factor", "net_profit", "max_drawdown", "trade_count"}
    assert cmp["forward"]["mode"] == "REPLAY" and cmp["backtest"]["id"] == bt["id"]
    assert cmp["forward"]["metrics"]["trade_count"] == len(c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()["trades"])
    assert "never merged" in cmp["note"] and any("REPLAY" in w for w in cmp["warnings"])
    # forward runs and backtests stay in separate lists
    assert all("mode" not in b for b in c.get("/api/v1/backtests", headers=H).json())
    assert [r["id"] for r in c.get("/api/v1/forward/runs", headers=H).json()] == [run["id"]]


# ---------------------------------------------------------------------------------------------- LIVE (FIXTURE ticks)
ALWAYS_LONG = {"indicators": {}, "entry_long": {"all": [{"op": "gt", "left": "close", "right": 0}]},
               "stop_loss": {"type": "points", "value": 5}, "take_profit": {"type": "points", "value": 10}}


def _ticks(engine, prices: list[tuple[datetime, str]], provenance: str = "FIXTURE", provider: str = "fixture_feed") -> None:
    from app.models import ProviderTick, User

    with sessionmaker(bind=engine)() as db:
        u = db.scalars(select(User)).first()
        for ts, p in prices:
            px = D(p)
            db.add(ProviderTick(user_id=u.id, symbol="XAUUSD", provider_id=provider, provider_symbol="XAU/USD", bid=px - D("0.15"),
                                ask=px + D("0.15"), last=px, source_timestamp=ts, received_timestamp=ts, provenance=provenance,
                                delivery="POLL", quality=90))
        db.commit()


def _live_setup(c):  # type: ignore[no-untyped-def]
    assert c.put("/api/v1/instruments/XAUUSD/spec", json=FULL, headers=H).status_code == 200
    acc = c.post("/api/v1/accounts", json={"alias": "Paper", "account_type": "PAPER", "currency": "USD", "initial_balance": "10000"},
                 headers=H).json()
    s = c.post("/api/v1/strategies", json={"name": "Always long (test)", "definition": ALWAYS_LONG}, headers=H).json()
    now = datetime.now(UTC)
    _ticks(c.engine, [(now - timedelta(seconds=10 * k), "2650.00") for k in range(60, 0, -1)])
    return acc, s["version_id"], now


def test_live_decides_only_on_fresh_closed_bars_and_fills_on_same_provenance(db_client) -> None:  # type: ignore[no-untyped-def]
    from app.models import ForwardRun

    c = db_client
    acc, ver, _ = _live_setup(c)
    body = {"mode": "LIVE", "strategy_version_id": ver, "symbol": "XAUUSD", "timeframe": "M1", "volume": "0.1",
            "provider_id": "fixture_feed", "account_id": acc["id"]}
    run = c.post("/api/v1/forward/runs", json=body, headers=H).json()
    assert run["data_class"] == "FIXTURE" and run["label"].startswith("LIVE")
    c.post(f"/api/v1/forward/runs/{run['id']}/start", headers=H)
    # bars that closed before the run started are history only
    assert _step(c, run["id"])["step"]["processed"] == 0
    # pretend the run started 5 minutes ago: older closed bars are now LATE, only the freshest closed bar is decided
    with sessionmaker(bind=c.engine)() as db:
        r = db.get(ForwardRun, __import__("uuid").UUID(run["id"]))
        r.state = dict(r.state) | {"decide_after": (datetime.now(UTC) - timedelta(minutes=5)).isoformat()}
        db.commit()
    s = _step(c, run["id"])["step"]
    decs = _decisions(c, run["id"])
    assert s["processed"] == len(decs) >= 3
    assert all(d["action"] == "SKIPPED_LATE" for d in decs[:-1])
    last = decs[-1]
    assert last["action"] == "ENTER_LONG" and last["outcome"] == "EXECUTED", last
    assert last["data_class"] == "FIXTURE" and last["bar"]["provenance"] == ["FIXTURE"]
    assert last["decided_at"] >= last["data_timestamp"]
    rep = c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()
    t = rep["trades"][0]
    assert t["status"] == "OPEN" and D(t["entry_price"]) == D("2650.15") and t["entry_spread"] == "0.3"
    assert D(t["stop_loss"]) == D("2645.15") and D(t["take_profit"]) == D("2660.15")
    # re-stepping right away records nothing new (cursor) and places no second order
    assert _step(c, run["id"])["step"]["processed"] == 0
    # the paper engine stops the position out on a live (FIXTURE) quote; the forward run records the result
    _ticks(c.engine, [(datetime.now(UTC), "2640.00")])
    _step(c, run["id"])
    rep = c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()
    t = rep["trades"][0]
    assert t["status"] == "CLOSED" and t["exit_reason"] == "STOP_LOSS" and D(t["exit_price"]) == D("2639.85")
    # (2639.85 - 2650.15) x 0.1 x 100 = -103.00 ; commission 0.70 -> net -103.70
    assert D(t["net_pnl"]) == D("-103.70") and rep["metrics"]["net_profit"] == "-103.70"


def test_live_refuses_demo_data_and_fills_on_other_sources(db_client) -> None:  # type: ignore[no-untyped-def]
    from app.models import ForwardRun

    c = db_client
    acc, ver, now = _live_setup(c)
    _ticks(c.engine, [(now - timedelta(seconds=5), "2650")], provenance="DEMO", provider="demo_feed")
    body = {"mode": "LIVE", "strategy_version_id": ver, "symbol": "XAUUSD", "timeframe": "M1", "volume": "0.1",
            "provider_id": "demo_feed", "account_id": acc["id"]}
    assert c.post("/api/v1/forward/runs", json=body, headers=H).json()["detail"]["code"] == "PROVENANCE_NOT_ALLOWED"
    assert c.post("/api/v1/forward/runs", json=body | {"provider_id": "nobody"}, headers=H).status_code == 409
    run = c.post("/api/v1/forward/runs", json=body | {"provider_id": "fixture_feed"}, headers=H).json()
    c.post(f"/api/v1/forward/runs/{run['id']}/start", headers=H)
    # the latest quote now comes from another provider (DEMO): the decision is recorded but never filled on it
    _ticks(c.engine, [(datetime.now(UTC), "2651")], provenance="DEMO", provider="demo_feed")
    with sessionmaker(bind=c.engine)() as db:
        r = db.get(ForwardRun, __import__("uuid").UUID(run["id"]))
        r.state = dict(r.state) | {"decide_after": (datetime.now(UTC) - timedelta(minutes=3)).isoformat()}
        db.commit()
    _step(c, run["id"])
    last = _decisions(c, run["id"])[-1]
    assert last["action"] == "ENTER_LONG" and last["outcome"] == "REJECTED" and "FIXTURE" in last["outcome_detail"]
    assert c.get(f"/api/v1/forward/runs/{run['id']}", headers=H).json()["trades"] == []
