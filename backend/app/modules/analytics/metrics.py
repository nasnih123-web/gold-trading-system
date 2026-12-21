"""Real, tested performance metric formulas (used by Backtest/Analytics in later phases).

Pure functions over Decimal P&L lists. They return None when the sample cannot support a value,
instead of fabricating one.
"""

from __future__ import annotations

from decimal import Decimal
from statistics import mean, pstdev

ZERO = Decimal(0)


def win_rate(pnls: list[Decimal]) -> Decimal | None:
    if not pnls:
        return None
    return Decimal(sum(1 for p in pnls if p > 0)) / Decimal(len(pnls))


def profit_factor(pnls: list[Decimal]) -> Decimal | None:
    gains = sum((p for p in pnls if p > 0), ZERO)
    losses = -sum((p for p in pnls if p < 0), ZERO)
    if losses == 0:
        return None
    return gains / losses


def expectancy(pnls: list[Decimal]) -> Decimal | None:
    if not pnls:
        return None
    return sum(pnls, ZERO) / Decimal(len(pnls))


def max_drawdown(equity: list[Decimal]) -> Decimal | None:
    """Maximum peak-to-trough decline as a fraction of the peak."""
    if len(equity) < 2:
        return None
    peak, mdd = equity[0], ZERO
    for v in equity:
        peak = max(peak, v)
        if peak > 0:
            mdd = max(mdd, (peak - v) / peak)
    return mdd


def sharpe_ratio(returns: list[float], periods_per_year: int = 252) -> float | None:
    if len(returns) < 2:
        return None
    sd = pstdev(returns)
    if sd == 0:
        return None
    return mean(returns) / sd * periods_per_year**0.5


MIN_TRADES_FOR_SIGNIFICANCE = 100
