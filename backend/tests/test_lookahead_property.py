"""Generic look-ahead property test (KNOWN_ISSUES #26).

For 120 randomly generated strategy definitions (random indicators, operators, ALL/ANY groups, exits, stops, targets,
trailing stops, time exits, sizing) on random price paths, everything the engine decides before bar N must be
identical whether the future after N is absent, the real continuation, or a completely different random future.
Covers signals (entry/exit group evaluation), trades, equity, and walk-forward warm-up (no entry before trade_from).
Seeded, so failures are reproducible.
"""

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from app.modules.backtesting.engine import BacktestConfig, Candle, run_backtest
from app.modules.strategies.rules import StrategyDefinition, compute_series, eval_group

T0 = datetime(2026, 1, 5, tzinfo=UTC)
CASES = 120


def path(rnd: random.Random, n: int, start: float = 2000.0, t0: datetime = T0) -> list[Candle]:
    out, p = [], start
    for i in range(n):
        o = p
        c = o * (1 + rnd.gauss(0, 0.004))
        h = max(o, c) * (1 + abs(rnd.gauss(0, 0.002)))
        lo = min(o, c) * (1 - abs(rnd.gauss(0, 0.002)))
        out.append(Candle(t0 + timedelta(hours=i), round(o, 2), round(h, 2), round(lo, 2), round(c, 2)))
        p = c
    return out


def random_definition(rnd: random.Random) -> dict:
    inds = {}
    for k in range(rnd.randint(1, 4)):
        t = rnd.choice(["sma", "ema", "rsi", "atr", "highest", "lowest"])
        inds[f"i{k}"] = {"type": t, "period": rnd.randint(2, 40), "source": rnd.choice(["open", "high", "low", "close"])}
    names = list(inds) + ["open", "high", "low", "close"]

    def operand(prefer_series: bool = False):  # type: ignore[no-untyped-def]
        if prefer_series or rnd.random() < 0.7:
            return rnd.choice(names)
        return round(rnd.uniform(20, 2100), 2)

    def cond():  # type: ignore[no-untyped-def]
        return {"op": rnd.choice(["cross_above", "cross_below", "gt", "lt"]), "left": operand(True), "right": operand()}

    def group():  # type: ignore[no-untyped-def]
        g = {}
        if rnd.random() < 0.7:
            g["all"] = [cond() for _ in range(rnd.randint(1, 3))]
        if rnd.random() < 0.5 or not g:
            g["any"] = [cond() for _ in range(rnd.randint(1, 3))]
        return g

    d: dict = {"indicators": inds, "entry_long": group()}
    if rnd.random() < 0.6:
        d["entry_short"] = group()
    if rnd.random() < 0.5:
        d["exit_long"] = group()
    if rnd.random() < 0.3:
        d["exit_short"] = group()
    d["stop_loss"] = rnd.choice([{"type": "atr", "value": round(rnd.uniform(0.5, 3), 2), "period": rnd.randint(5, 30)},
                                 {"type": "percent", "value": round(rnd.uniform(0.1, 2), 2)},
                                 {"type": "points", "value": round(rnd.uniform(2, 40), 2)}])
    if rnd.random() < 0.7:
        d["take_profit"] = rnd.choice([{"type": "r_multiple", "value": round(rnd.uniform(0.5, 4), 2)},
                                       {"type": "percent", "value": round(rnd.uniform(0.1, 3), 2)},
                                       {"type": "points", "value": round(rnd.uniform(2, 60), 2)}])
    if rnd.random() < 0.3:
        d["trailing_stop"] = rnd.choice([{"type": "atr", "value": 2.0, "period": 14}, {"type": "points", "value": 10.0}])
    if rnd.random() < 0.3:
        d["exit_after_bars"] = rnd.randint(1, 30)
    return d


def config(rnd: random.Random) -> BacktestConfig:
    risk = rnd.random() < 0.4
    return BacktestConfig(
        initial_capital=D(rnd.choice(["500", "5000", "50000"])), volume_lots=D("0.1"), contract_size=D("100"),
        spread=D(str(round(rnd.uniform(0, 0.5), 2))), slippage=D(str(round(rnd.uniform(0, 0.2), 2))),
        commission_per_lot=D(str(round(rnd.uniform(0, 5), 2))), oos_fraction=0.0, monte_carlo_runs=0,
        sizing="risk" if risk else "fixed", risk_pct=D("1"), swap_long_per_lot_night=D("-1"), swap_short_per_lot_night=D("-1"),
    )


def key(t):  # type: ignore[no-untyped-def]
    return (t.direction, t.entry_index, t.exit_index, t.entry_price, t.exit_price, t.volume, t.pnl, t.exit_reason)


@pytest.mark.parametrize("case", range(CASES))
def test_decisions_before_n_do_not_depend_on_the_future(case: int) -> None:
    rnd = random.Random(1000 + case)
    defn = StrategyDefinition.model_validate(random_definition(rnd))
    cfg = config(rnd)
    full = path(rnd, 420)
    n = rnd.randint(120, 380)
    alt_future = path(random.Random(99_000 + case), 420 - n, start=full[n - 1].c, t0=full[n - 1].t + timedelta(hours=1))
    variants = [full[:n], full, full[:n] + alt_future]
    runs = [run_backtest(defn, v, cfg) for v in variants]
    base = [key(t) for t in runs[0].trades if t.exit_index < n - 1]
    for r in runs[1:]:
        assert [key(t) for t in r.trades if t.exit_index < n - 1] == base
        assert r.equity[: n - 1] == runs[0].equity[: n - 1]
    # signal evaluation per bar
    series = []
    for v in variants:
        o, h, lo, c = ([getattr(k, f) for k in v] for f in ("o", "h", "l", "c"))
        series.append(compute_series(defn, o, h, lo, c))
    for i in range(n - 1):
        for g in (defn.entry_long, defn.entry_short, defn.exit_long, defn.exit_short):
            vals = {eval_group(s, g, i) for s in series}
            assert len(vals) == 1, f"bar {i}: group result depends on the future"


@pytest.mark.parametrize("case", range(20))
def test_walk_forward_warmup_takes_no_entries(case: int) -> None:
    rnd = random.Random(5000 + case)
    defn = StrategyDefinition.model_validate(random_definition(rnd))
    data = path(rnd, 400)
    start = rnd.randint(50, 300)
    r = run_backtest(defn, data, config(rnd), trade_from=start)
    assert all(t.entry_index >= start for t in r.trades)


def test_property_cases_are_not_vacuous() -> None:
    """Guard: enough random cases must actually trade before N, otherwise the property test proves nothing."""
    with_trades = 0
    for case in range(CASES):
        rnd = random.Random(1000 + case)
        defn = StrategyDefinition.model_validate(random_definition(rnd))
        cfg = config(rnd)
        full = path(rnd, 420)
        n = rnd.randint(120, 380)
        with_trades += any(t.exit_index < n - 1 for t in run_backtest(defn, full[:n], cfg).trades)
    assert with_trades >= 30
