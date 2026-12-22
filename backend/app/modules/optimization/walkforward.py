"""Grid optimisation and rolling walk-forward analysis on top of the real backtest engine.

Nothing here is simulated: every score is a full engine run. Guards against overfitting:
* hard cap on the number of parameter combinations,
* a minimum trade count below which a combination is not scored,
* walk-forward: parameters are chosen on a training window and judged only on the following unseen window.
"""

from __future__ import annotations

import copy
import itertools
from dataclasses import replace
from decimal import Decimal as D
from typing import Any, Literal

from app.modules.analytics import metrics as M
from app.modules.backtesting.engine import BacktestConfig, Candle, Trade, run_backtest, stats
from app.modules.strategies.rules import StrategyDefinition

Objective = Literal["profit_factor", "expectancy", "net_profit"]
MAX_COMBINATIONS = 200
MAX_ENGINE_RUNS = 1200


class OptimizationError(ValueError):
    pass


def set_path(obj: dict, path: str, value: Any) -> None:
    parts = path.split(".")
    cur: Any = obj
    for p in parts[:-1]:
        cur = cur[int(p)] if isinstance(cur, list) else cur[p]
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    elif last in cur:
        cur[last] = value
    else:
        raise KeyError(path)


def expand(base: dict, grid: dict[str, list[Any]]) -> list[tuple[dict, dict]]:
    if not grid:
        raise OptimizationError("grid is empty")
    keys = list(grid)
    combos = list(itertools.product(*(grid[k] for k in keys)))
    if len(combos) > MAX_COMBINATIONS:
        raise OptimizationError(f"{len(combos)} combinations exceed the limit of {MAX_COMBINATIONS}")
    out = []
    for values in combos:
        d = copy.deepcopy(base)
        params = dict(zip(keys, values, strict=True))
        for k, v in params.items():
            try:
                set_path(d, k, v)
            except (KeyError, IndexError, ValueError) as exc:
                raise OptimizationError(f"unknown parameter path: {k}") from exc
        StrategyDefinition.model_validate(d)  # every candidate must still be a valid strategy
        out.append((params, d))
    return out


def score(trades: list[Trade], objective: Objective, min_trades: int) -> float | None:
    if len(trades) < min_trades:
        return None
    pnls = [t.pnl for t in trades]
    if objective == "profit_factor":
        pf = M.profit_factor(pnls)
        return float(pf) if pf is not None else None
    if objective == "expectancy":
        ex = M.expectancy(pnls)
        return float(ex) if ex is not None else None
    return float(sum(pnls, D(0)))


def _row(params: dict, trades: list[Trade], objective: Objective, min_trades: int, equity: list[D]) -> dict:
    st = stats(trades)
    mdd = M.max_drawdown([max(v, D(0)) for v in equity]) if equity else None
    return {
        "params": params,
        "score": score(trades, objective, min_trades),
        "trades": st["total_trades"],
        "profit_factor": st["profit_factor"],
        "net_profit": st["net_profit"],
        "win_rate": st["win_rate"],
        "max_drawdown": float(mdd) if mdd is not None else None,
    }


def optimize(
    base: dict,
    candles: list[Candle],
    cfg: BacktestConfig,
    grid: dict[str, list[Any]],
    objective: Objective,
    min_trades: int,
    trade_from: int = 0,
) -> list[dict]:
    cfg = replace(cfg, oos_fraction=0.0)
    rows = []
    for params, d in expand(base, grid):
        r = run_backtest(StrategyDefinition.model_validate(d), candles, cfg, trade_from=trade_from)
        rows.append(_row(params, r.trades, objective, min_trades, [v for _, v in r.equity]))
    rows.sort(key=lambda x: (x["score"] is not None, x["score"] or 0.0), reverse=True)
    return rows


def walk_forward(
    base: dict,
    candles: list[Candle],
    cfg: BacktestConfig,
    grid: dict[str, list[Any]],
    objective: Objective,
    min_trades: int,
    folds: int = 4,
    train_ratio: int = 3,
    warmup: int = 200,
) -> dict:
    """Rolling windows: train = train_ratio segments, test = the next segment; windows slide by one segment."""
    combos = len(expand(base, grid))
    if combos * folds > MAX_ENGINE_RUNS:
        raise OptimizationError(f"{combos} combinations x {folds} folds exceeds {MAX_ENGINE_RUNS} engine runs")
    n = len(candles)
    seg = n // (folds + train_ratio)
    if seg < 50:
        raise OptimizationError("not enough bars for this many folds")
    cfg0 = replace(cfg, oos_fraction=0.0)
    fold_rows: list[dict[str, Any]] = []
    oos_trades: list[Trade] = []
    is_scores: list[float] = []
    oos_scores: list[float] = []
    for f in range(folds):
        tr_a, tr_b = f * seg, (f + train_ratio) * seg
        te_b = tr_b + seg if f < folds - 1 else n
        ranked = optimize(base, candles[tr_a:tr_b], cfg0, grid, objective, min_trades)
        best = ranked[0]
        if best["score"] is None:
            fold_rows.append(
                {
                    "fold": f + 1,
                    "train_window": [candles[tr_a].t.isoformat(), candles[tr_b - 1].t.isoformat()],
                    "test_window": [candles[tr_b].t.isoformat(), candles[te_b - 1].t.isoformat()],
                    "best_params": None,
                    "train_score": None,
                    "result": None,
                    "note": f"no combination reached {min_trades} trades",
                }
            )
            continue
        d = copy.deepcopy(base)
        for k, v in best["params"].items():
            set_path(d, k, v)
        w0 = max(0, tr_b - warmup)  # indicator warm-up only; entries start at the test window
        r = run_backtest(StrategyDefinition.model_validate(d), candles[w0:te_b], cfg0, trade_from=tr_b - w0)
        test_row = _row(best["params"], r.trades, objective, 1, [v for _, v in r.equity])
        oos_trades.extend(r.trades)
        is_scores.append(best["score"])
        if test_row["score"] is not None:
            oos_scores.append(test_row["score"])
        fold_rows.append(
            {
                "fold": f + 1,
                "train_window": [candles[tr_a].t.isoformat(), candles[tr_b - 1].t.isoformat()],
                "test_window": [candles[tr_b].t.isoformat(), candles[te_b - 1].t.isoformat()],
                "best_params": best["params"],
                "train_score": best["score"],
                "result": test_row,
            }
        )
    combined = stats(oos_trades)
    # Chained out-of-sample equity (KNOWN_ISSUES #15): the unseen test-fold trades in time order applied to one account.
    # Folds were still sized from initial capital; this curve shows the combined unseen P&L path, not a re-sized run.
    chained, e = [], cfg.initial_capital
    chained.append({"t": candles[train_ratio * seg].t.isoformat(), "equity": str(e)})
    for t in sorted(oos_trades, key=lambda x: x.exit_time):
        e += t.pnl
        chained.append({"t": t.exit_time.isoformat(), "equity": str(e)})
    chained_mdd = M.max_drawdown([max(D(x["equity"]), D(0)) for x in chained])
    efficiency = None
    if is_scores and oos_scores and objective != "net_profit":
        mean_is = sum(is_scores) / len(is_scores)
        efficiency = (sum(oos_scores) / len(oos_scores)) / mean_is if mean_is else None
    stable = len({tuple(sorted((k, str(v)) for k, v in (r["best_params"] or {}).items())) for r in fold_rows}) == 1
    return {
        "objective": objective,
        "folds": fold_rows,
        "combinations": combos,
        "oos_combined": combined,
        "efficiency": efficiency,
        "params_stable_across_folds": stable,
        "oos_equity_curve": chained,
        "oos_final_equity": str(e),
        "oos_max_drawdown": float(chained_mdd) if chained_mdd is not None else None,
        "note": "Each test window is unseen by the optimisation that chose its parameters.",
    }
