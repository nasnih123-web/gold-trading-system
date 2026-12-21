from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest
from pydantic import ValidationError

from app.modules.backtesting.csv_import import CsvError, parse_csv
from app.modules.backtesting.engine import BacktestConfig, Candle, run_backtest, summarize
from app.modules.strategies.rules import StrategyDefinition, ema, rsi, sma

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def bars(rows: list[tuple[float, float, float, float]]) -> list[Candle]:
    return [Candle(T0 + timedelta(hours=i), *r) for i, r in enumerate(rows)]


def cfg(**kw):  # type: ignore[no-untyped-def]
    base = dict(
        initial_capital=D("1000"),
        volume_lots=D("1"),
        contract_size=D("1"),
        spread=D("0"),
        slippage=D("0"),
        commission_per_lot=D("0"),
        oos_fraction=0.0,
        monte_carlo_runs=0,
    )
    base.update(kw)
    return BacktestConfig(**base)  # type: ignore[arg-type]


BREAKOUT = StrategyDefinition.model_validate(
    {
        "entry_long": {"all": [{"op": "gt", "left": "close", "right": 100.5}]},
        "stop_loss": {"type": "points", "value": 1},
        "take_profit": {"type": "points", "value": 2},
    }
)
FLAT = (100.0, 100.2, 99.8, 100.0)


def test_indicators_known_values() -> None:
    assert sma([1, 2, 3, 4], 2)[1:] == [1.5, 2.5, 3.5]
    e = ema([1, 2, 3, 4, 5], 3)
    assert e[2] == 2.0 and e[3] == pytest.approx(3.0) and e[4] == pytest.approx(4.0)
    assert rsi([float(i) for i in range(20)], 14)[-1] == 100.0


def test_next_bar_open_fill_and_target() -> None:
    # bar2 closes above 100.5 -> buy at bar3 open (101); TP = 103 hit on bar4
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.5, 100.5, 101.2), (101.2, 103.5, 101, 103)])
    r = run_backtest(BREAKOUT, data, cfg())
    assert len(r.trades) == 1
    t = r.trades[0]
    assert t.entry_index == 3 and t.entry_price == D("101") and t.exit_reason == "TARGET"
    assert t.exit_price == D("103") and t.pnl == D("2.00")


def test_stop_assumed_first_when_both_touched() -> None:
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 104, 99, 101)])
    t = run_backtest(BREAKOUT, data, cfg()).trades[0]
    assert t.exit_reason == "STOP" and t.exit_price == D("100") and t.pnl == D("-1.00")


def test_gap_through_stop_fills_at_open() -> None:
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.2, 100.9, 101), (98, 98.5, 97, 98)])
    t = run_backtest(BREAKOUT, data, cfg()).trades[0]
    assert t.exit_reason == "STOP" and t.exit_price == D("98")


def test_costs_are_against_the_trader() -> None:
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.2, 100.9, 101), (98, 98.5, 97, 98)])
    t = run_backtest(BREAKOUT, data, cfg(spread=D("0.2"), slippage=D("0.05"), commission_per_lot=D("1"))).trades[0]
    assert t.entry_price == D("101.15")  # open + half spread + slippage
    assert t.exit_price == D("97.85")  # (open - half spread) - slippage
    assert t.commission == D("2.00")
    assert t.pnl == D("97.85") - D("101.15") - D("2")


def test_summary_reports_no_fabricated_sharpe_and_small_sample_warning() -> None:
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 103.5, 101, 103)])
    s = summarize(run_backtest(BREAKOUT, data, cfg()), cfg(), "H1")
    assert s["metrics"]["total_trades"] == 1
    assert s["metrics"]["profit_factor"] is None  # no losses -> undefined, not infinity
    assert s["walk_forward"] is None
    assert any("not statistically significant" in w for w in s["warnings"])


def test_monte_carlo_on_real_trades() -> None:
    from app.modules.strategies.rules import TEMPLATES
    from app.services.demo_data import candles

    data = [Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"]) for k in candles("XAUUSD", "H1", 3000)]
    defn = StrategyDefinition.model_validate(TEMPLATES["EMA Trend Cross"])
    c = cfg(initial_capital=D("100"), volume_lots=D("0.01"), contract_size=D("100"), monte_carlo_runs=200, oos_fraction=0.3)
    s = summarize(run_backtest(defn, data, c), c, "H1")
    assert s["metrics"]["total_trades"] >= 10
    assert s["monte_carlo"]["runs"] == 200
    assert 0 <= s["monte_carlo"]["probability_of_loss"] <= 1
    assert s["in_sample"]["total_trades"] + s["out_of_sample"]["total_trades"] == s["metrics"]["total_trades"]
    # deterministic
    s2 = summarize(run_backtest(defn, data, c), c, "H1")
    assert s2["metrics"] == s["metrics"]


def test_definition_validation() -> None:
    with pytest.raises(ValidationError):
        StrategyDefinition.model_validate({"stop_loss": {"type": "points", "value": 1}})  # no entry
    with pytest.raises(ValidationError):
        StrategyDefinition.model_validate(
            {"entry_long": {"all": [{"op": "gt", "left": "nope", "right": 1}]}, "stop_loss": {"type": "points", "value": 1}}
        )
    with pytest.raises(ValidationError):  # extra keys (e.g. smuggled code) are rejected
        StrategyDefinition.model_validate(
            {
                "entry_long": {"all": [{"op": "gt", "left": "close", "right": 1}]},
                "stop_loss": {"type": "points", "value": 1},
                "code": "import os",
            }
        )


def test_csv_mt5_export() -> None:
    text = (
        "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\n"
        "2024.01.02\t01:00:00\t2063.5\t2065.1\t2062.0\t2064.2\t1200\n"
        "2024.01.02\t02:00:00\t2064.2\t2066.0\t2063.9\t2065.5\t900\n"
    )
    c = parse_csv(text)
    assert len(c) == 2 and c[0].t == datetime(2024, 1, 2, 1, tzinfo=UTC) and c[1].c == 2065.5


def test_csv_rejects_bad_rows() -> None:
    with pytest.raises(CsvError):
        parse_csv("date,open,high,low,close\n2024-01-01,10,9,8,9.5\n")  # high < open
    with pytest.raises(CsvError):
        parse_csv("foo,bar\n1,2\n")
    with pytest.raises(CsvError):
        parse_csv("date,open,high,low,close\n2024-01-01,1,2,0.5,1\n2024-01-01,1,2,0.5,1\n")  # duplicate


def test_trading_stops_when_account_is_wiped() -> None:
    # Each trade loses 3 on 1-unit size with capital 5 -> after 2 losses equity <= 0, no third trade.
    lose = [FLAT, FLAT, (100, 101, 100, 101), (101, 101.2, 97.5, 98)]
    data = bars(
        lose + [FLAT, (100, 101, 100, 101), (101, 101.2, 97.5, 98)] + [FLAT, (100, 101, 100, 101), (101, 101.2, 97.5, 98)]
    )
    defn = StrategyDefinition.model_validate(
        {
            "entry_long": {"all": [{"op": "gt", "left": "close", "right": 100.5}]},
            "stop_loss": {"type": "points", "value": 3},
        }
    )
    r = run_backtest(defn, data, cfg(initial_capital=D("5")))
    assert len(r.trades) == 2
    assert any("reached zero" in w for w in r.warnings)


def test_drawdowns_are_capped_at_100_percent() -> None:
    from app.modules.strategies.rules import TEMPLATES
    from app.services.demo_data import candles

    data = [Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"]) for k in candles("XAUUSD", "H1", 3000)]
    defn = StrategyDefinition.model_validate(TEMPLATES["EMA Trend Cross"])
    c = cfg(
        initial_capital=D("100"), volume_lots=D("0.01"), contract_size=D("100"), monte_carlo_runs=300, commission_per_lot=D("3.5")
    )
    s = summarize(run_backtest(defn, data, c), c, "H1")
    assert s["metrics"]["max_drawdown"] <= 1
    assert all(p["drawdown_pct"] <= 100 for p in s["drawdown_curve"])
    if s["monte_carlo"]:
        assert s["monte_carlo"]["max_drawdown_p95"] <= 1 and 0 <= s["monte_carlo"]["probability_of_ruin"] <= 1


def test_risk_sizing_rounds_down_and_skips_below_min_lot() -> None:
    # stop distance 3 points, contract 1, risk 10% of 100 = 10 -> raw 3.33 lots -> 3.3 with step 0.1
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.2, 97.5, 98)])
    defn = StrategyDefinition.model_validate(
        {"entry_long": {"all": [{"op": "gt", "left": "close", "right": 100.5}]}, "stop_loss": {"type": "points", "value": 3}}
    )
    c = cfg(initial_capital=D("100"), sizing="risk", risk_pct=D("10"), min_lot=D("0.1"), lot_step=D("0.1"))
    r = run_backtest(defn, data, c)
    assert r.trades[0].volume == D("3.3")
    # 1% of 100 = 1 -> 0.33 lots < min_lot 1 -> skipped, never upsized
    c2 = cfg(initial_capital=D("100"), sizing="risk", risk_pct=D("1"), min_lot=D("1"), lot_step=D("0.1"))
    r2 = run_backtest(defn, data, c2)
    assert r2.trades == [] and r2.skipped_too_small == 1


def test_warmup_bars_take_no_entries() -> None:
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.2, 97.5, 98)])
    defn = StrategyDefinition.model_validate(
        {"entry_long": {"all": [{"op": "gt", "left": "close", "right": 100.5}]}, "stop_loss": {"type": "points", "value": 3}}
    )
    assert run_backtest(defn, data, cfg(), trade_from=len(data)).trades == []


def test_walk_forward_uses_unseen_windows_and_validates_grid() -> None:
    import pytest

    from app.modules.optimization.walkforward import OptimizationError, expand, walk_forward
    from app.modules.strategies.rules import TEMPLATES
    from app.services.demo_data import candles

    data = [Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"]) for k in candles("XAUUSD", "H1", 3000)]
    base = TEMPLATES["EMA Trend Cross"]
    c = cfg(initial_capital=D("5000"), volume_lots=D("0.01"), contract_size=D("100"))
    w = walk_forward(base, data, c, {"indicators.fast.period": [10, 20]}, "profit_factor", 3, folds=3)
    assert len(w["folds"]) == 3
    for f in w["folds"]:
        assert f["train_window"][1] < f["test_window"][0]  # test strictly after train
    with pytest.raises(OptimizationError):
        expand(base, {"indicators.nope.period": [1]})
    with pytest.raises(OptimizationError):
        expand(base, {"indicators.fast.period": list(range(2, 300))})
