"""Engine 1.5.0: stop-out, negative-balance option, trailing stop, time exit, swap, Sharpe sign (#27), Monte Carlo (#11)."""

from decimal import Decimal as D

from app.modules.backtesting.engine import monte_carlo, run_backtest, summarize
from app.modules.strategies.rules import StrategyDefinition
from tests.test_backtest import FLAT, bars, cfg

LONG = {"entry_long": {"all": [{"op": "gt", "left": "close", "right": 100.5}]}}


def test_stop_out_closes_at_worst_price_and_nbp_floors_balance() -> None:
    d = StrategyDefinition.model_validate(LONG | {"stop_loss": {"type": "points", "value": 50}})
    # entry 101 at bar3 open with 10 lots, capital 100: bar4 low 90 -> equity 100 + (90-101)*10 = -10 -> STOP_OUT at 90
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.5, 100.5, 101.2), (101.2, 101.3, 90, 95), FLAT])
    r = run_backtest(d, data, cfg(initial_capital=D("100"), volume_lots=D("10")))
    assert r.trades[0].exit_reason == "STOP_OUT" and r.trades[0].exit_price == D("90") and r.stop_outs == 1
    assert r.trades[0].pnl == D("-110.00")  # broker without negative-balance protection: debt possible
    r2 = run_backtest(d, data, cfg(initial_capital=D("100"), volume_lots=D("10"), negative_balance_protection=True))
    assert r2.trades[0].pnl == D("-100.00") and r2.negative_balance_absorbed == D("10")
    assert any("Negative-balance protection" in w for w in r2.warnings)


def test_trailing_stop_moves_with_closed_bars_only() -> None:
    d = StrategyDefinition.model_validate(LONG | {"stop_loss": {"type": "points", "value": 1},
                                                  "trailing_stop": {"type": "points", "value": 1}})
    # entry 101 (bar3). bar3 high 102 -> trail to 101 from bar4. bar4 high 104 -> trail 103 from bar5. bar5 low 102.5 -> stop 103
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 102, 100.8, 101.5), (101.5, 104, 101.2, 103.8), (103.8, 103.9, 102.5, 103), FLAT])
    t = run_backtest(d, data, cfg()).trades[0]
    assert t.exit_reason == "STOP" and t.exit_index == 5 and t.exit_price == D("103")


def test_time_exit_fills_next_open() -> None:
    d = StrategyDefinition.model_validate(LONG | {"stop_loss": {"type": "points", "value": 5}, "exit_after_bars": 2})
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.2, 100.9, 101), (101, 101.2, 100.9, 101.1), (101.4, 101.5, 101, 101.2)])
    t = run_backtest(d, data, cfg()).trades[0]
    assert t.entry_index == 3 and t.exit_reason == "SIGNAL" and t.exit_index == 5 and t.exit_price == D("101.4")


def test_swap_charged_per_night() -> None:
    from datetime import UTC, datetime, timedelta

    from app.modules.backtesting.engine import Candle

    t0 = datetime(2026, 1, 5, 20, tzinfo=UTC)
    rows = [FLAT, FLAT, (100, 101, 100, 101)] + [(101, 101.2, 100.9, 101)] * 6
    data = [Candle(t0 + timedelta(hours=4 * i), *r) for i, r in enumerate(rows)]  # crosses midnight
    d = StrategyDefinition.model_validate(LONG | {"stop_loss": {"type": "points", "value": 5}})
    t = run_backtest(d, data, cfg(swap_long_per_lot_night=D("-2"))).trades[0]
    assert t.swap == D("-2.00") and t.exit_reason == "END_OF_DATA"


def test_sharpe_cannot_be_positive_for_a_losing_account_and_is_none_when_ruined() -> None:
    d = StrategyDefinition.model_validate(LONG | {"stop_loss": {"type": "points", "value": 50}})
    data = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 101.5, 100.5, 101.2), (101.2, 101.3, 90, 95), FLAT])
    res = run_backtest(d, data, cfg(initial_capital=D("100"), volume_lots=D("10")))
    m = summarize(res, cfg(initial_capital=D("100")), "H1")["metrics"]
    assert m["sharpe_ratio"] is None
    up_down = bars([FLAT, FLAT, (100, 101, 100, 101), (101, 102, 100.9, 101.9), (101.9, 102, 99.5, 99.6), FLAT, FLAT])
    r2 = run_backtest(StrategyDefinition.model_validate(LONG | {"stop_loss": {"type": "points", "value": 1.5}}), up_down, cfg())
    m2 = summarize(r2, cfg(), "H1")["metrics"]
    if D(m2["net_profit"]) < 0 and m2["sharpe_ratio"] is not None:
        assert m2["sharpe_ratio"] <= 0


def test_monte_carlo_methods_and_compounding() -> None:
    from datetime import UTC, datetime

    from app.modules.backtesting.engine import Trade

    t = datetime(2026, 1, 1, tzinfo=UTC)
    trades = [Trade("BUY", i, i + 1, t, t, D(1), D(1), D(0), None, D(1), D(10) if i % 3 else D(-15), D(0), "X", "IS", D(1000))
              for i in range(30)]
    for method in ("shuffle", "bootstrap", "block_bootstrap"):
        a = monte_carlo(trades, cfg(monte_carlo_runs=200, mc_method=method, initial_capital=D(1000)))
        b = monte_carlo(trades, cfg(monte_carlo_runs=200, mc_method=method, initial_capital=D(1000)))
        assert a == b and a["method"] == method  # deterministic with the seed
    shuffle = monte_carlo(trades, cfg(monte_carlo_runs=50, initial_capital=D(1000)))
    assert shuffle["final_equity_p50"] == 1000 + sum(float(x.pnl) for x in trades)  # order does not change the sum
    comp = monte_carlo(trades, cfg(monte_carlo_runs=50, sizing="risk", initial_capital=D(1000)))
    assert comp["compounding"] is True
