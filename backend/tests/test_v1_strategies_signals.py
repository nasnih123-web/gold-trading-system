"""#18 version source_type/updated_at, Pine conversion, signals, walk-forward storage (#31) + chained OOS (#15), #28."""

import time

from tests.test_datasets_repro import _csv, _series
from tests.test_phase1_api import H

PINE = """//@version=5
strategy("EMA cross", overlay=true)
fast = ta.ema(close, 12)
slow = ta.ema(close, 26)
r = ta.rsi(close, 14)
longCond = ta.crossover(fast, slow) and r > 50
if longCond
    strategy.entry("L", strategy.long)
strategy.close("L", when=ta.crossunder(fast, slow))
strategy.exit("x", "L", stop=low - 10)
plot(fast)
"""


def _tmpl(c, name="EMA Trend Cross"):  # type: ignore[no-untyped-def]
    return next(r for r in c.get("/api/v1/strategies", headers=H).json() if r["name"] == name)


def test_new_version_source_type_and_updated_at(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    t = _tmpl(c)
    assert t["source_type"] == "TEMPLATE"
    time.sleep(0.01)
    v2 = c.post(f"/api/v1/strategies/{t['id']}/versions", json={"definition": t["definition"]}, headers=H).json()
    assert v2["version"] == 2 and v2["source_type"] == "DSL"  # an edited template is not the template
    v3 = c.post(f"/api/v1/strategies/{t['id']}/versions", json={"definition": t["definition"], "source_type": "VISUAL"}, headers=H).json()
    assert v3["source_type"] == "VISUAL" and v3["updated_at"] > t["updated_at"]
    assert c.get("/api/v1/strategies", headers=H).json()[0]["id"] == t["id"]  # moved to the top
    hist = c.get(f"/api/v1/strategies/{t['id']}/history", headers=H).json()
    assert [h["action"] for h in hist][:2] == ["strategy.version", "strategy.version"]
    one = c.get(f"/api/v1/strategies/{t['id']}/versions/1", headers=H).json()
    assert one["source_type"] == "TEMPLATE"


def test_pine_partial_conversion_reports_unsupported(db_client) -> None:  # type: ignore[no-untyped-def]
    r = db_client.post("/api/v1/strategies/convert/pine", json={"source": PINE}, headers=H).json()
    assert r["valid"] and r["executed"] is False and r["status"] == "DRAFT"
    d = r["definition"]
    assert d["indicators"]["fast"] == {"type": "ema", "period": 12, "source": "close"}
    assert d["entry_long"] == {"all": [{"op": "cross_above", "left": "fast", "right": "slow"}, {"op": "gt", "left": "r", "right": 50.0}]}
    assert d["exit_long"]["all"][0]["op"] == "cross_below"
    reasons = {u["text"].split("(")[0]: u["reason"] for u in r["unsupported"]}
    assert "strategy.exit" in reasons and "plot" in reasons
    bad = db_client.post("/api/v1/strategies/convert/pine", json={"source": "x = ta.macd(close, 12, 26, 9)"}, headers=H).json()
    assert bad["valid"] is False and bad["unsupported"]


def test_signal_scan_matches_backtest_decision(db_client) -> None:  # type: ignore[no-untyped-def]
    from datetime import datetime

    from app.modules.backtesting.engine import Candle
    from app.modules.strategies.rules import StrategyDefinition
    from app.services import demo_data
    from app.services.signals import evaluate

    c = db_client
    t = _tmpl(c, "Donchian Breakout")
    defn = StrategyDefinition.model_validate(t["definition"])
    candles = [Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"]) for k in demo_data.candles("XAUUSD", "H1", 600)]
    # find a bar where the backtest engine would enter and check evaluate() on the prefix says the same
    from app.modules.strategies.rules import compute_series, eval_group

    s = compute_series(defn, *([getattr(k, f) for k in candles] for f in ("o", "h", "l", "c")))
    i = next(i for i in range(60, 599) if eval_group(s, defn.entry_long, i))
    r = evaluate(defn, candles[: i + 1])
    assert r["direction"] == "BUY" and r["stop_loss"] < r["reference_price"]
    scan = c.post("/api/v1/signals/scan", json={"strategy_version_id": t["version_id"], "bars": i + 1}, headers=H).json()
    assert scan["direction"] == "BUY" and scan["data_class"] == "DEMO" and scan["id"]
    sigs = c.get("/api/v1/signals", headers=H).json()
    assert sigs[0]["id"] == scan["id"] and sigs[0]["strategy"] == "Donchian Breakout"
    assert any(n["category"] == "SIGNAL" for n in c.get("/api/v1/notifications", headers=H).json())


def test_walk_forward_is_stored_reproducible_and_chained(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    t = _tmpl(c)
    body = {"strategy_version_id": t["version_id"], "bars": 2400, "contract_size": "100", "monte_carlo_runs": 0,
            "grid": {"indicators.fast.period": [10, 20], "indicators.slow.period": [50]}, "folds": 3, "train_ratio": 2, "min_trades": 1}
    r = c.post("/api/v1/backtests/walk-forward", json=body, headers=H)
    assert r.status_code == 200, r.text
    wf = r.json()
    assert wf["id"] and wf["oos_equity_curve"][0]["equity"] == "100" and wf["reproducibility"]["result_sha256"]
    assert c.get("/api/v1/backtests/walk-forward/runs", headers=H).json()[0]["id"] == wf["id"]
    rep = c.post(f"/api/v1/backtests/walk-forward/runs/{wf['id']}/reproduce", headers=H).json()
    assert rep["reproducible"] is True


def test_csv_import_converts_server_time_zone(db_client) -> None:  # type: ignore[no-untyped-def]
    c = db_client
    body = {"symbol": "XAUUSD", "timeframe": "H1", "data_class": "REAL", "source_label": "broker export", "csv": _csv(_series(120)),
            "source_timezone": "Europe/Athens"}
    ds = c.post("/api/v1/datasets", json=body, headers=H).json()
    assert ds["first_bar"].startswith("2026-01-04T22:00") and ds["source_timezone"] == "Europe/Athens"  # UTC+2 in winter
    assert ds["verification"] == "USER_DECLARED"
    assert c.post("/api/v1/datasets", json=body | {"source_timezone": "Mars/Base"}, headers=H).status_code == 422
