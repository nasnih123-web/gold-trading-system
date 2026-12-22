"""Forward-test performance report (Increment 6). Pure functions over CLOSED trades; every formula is stated here.

Inputs per trade: net P&L (after commission and swap, account currency), equity before the trade, entry/exit time,
slippage (price units), commission, swap, spread cost.

* win rate        = trades with net P&L > 0 / all trades
* profit factor   = sum of positive net P&L / |sum of negative net P&L|   (None when there is no losing trade)
* expectancy      = mean net P&L per trade
* net profit      = sum of net P&L
* max drawdown    = largest peak-to-trough fall of the closed-trade equity curve (initial equity, then after each
                    trade), as an amount and as a fraction of the peak
* per-trade return r_i = net P&L_i / equity before trade i
* Sharpe          = mean(r) / sample standard deviation(r) (n-1). PER TRADE, NOT ANNUALISED, risk-free rate 0.
                    None for fewer than 2 trades or zero dispersion.
* Sortino         = mean(r) / downside deviation, downside deviation = sqrt(sum(min(r_i, 0)^2) / n), target 0.
                    PER TRADE, NOT ANNUALISED. None for fewer than 2 trades or no losing trade.
* exposure        = time with an open position / observed period (first processed bar open .. last processed bar close)
* consecutive losses = longest run of trades with net P&L < 0
* average slippage = mean of (entry slippage + exit slippage) per trade, price units; costs are summed separately.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from math import sqrt
from statistics import mean, stdev
from typing import Any

D = Decimal
ZERO = D(0)
CENT = D("0.01")
MIN_TRADES_FOR_SIGNIFICANCE = 100  # same threshold as the backtest report
MIN_TRADES_VERY_SMALL = 30


@dataclass(frozen=True)
class ClosedTrade:
    net_pnl: Decimal
    equity_before: Decimal
    entry_time: datetime
    exit_time: datetime
    slippage: Decimal = ZERO  # entry + exit, price units (positive = against the trader)
    commission: Decimal = ZERO
    swap: Decimal = ZERO  # signed: negative = cost
    spread_cost: Decimal = ZERO


def _q(x: Decimal | None) -> str | None:
    return None if x is None else str(x.quantize(CENT))


def report(trades: list[ClosedTrade], initial_equity: Decimal, period_start: datetime | None,
           period_end: datetime | None) -> dict[str, Any]:
    n = len(trades)
    pnls = [t.net_pnl for t in trades]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gains, lost = sum(wins, ZERO), -sum(losses, ZERO)
    # equity curve and drawdown
    eq, peak, mdd_amt, mdd_frac = initial_equity, initial_equity, ZERO, ZERO
    for p in pnls:
        eq += p
        peak = max(peak, eq)
        if peak - eq > mdd_amt:
            mdd_amt = peak - eq
        if peak > 0:
            mdd_frac = max(mdd_frac, (peak - eq) / peak)
    rets = [float(t.net_pnl / t.equity_before) for t in trades if t.equity_before > 0]
    sharpe = sortino = None
    if len(rets) >= 2:
        sd = stdev(rets)
        sharpe = mean(rets) / sd if sd > 0 else None
        neg = [min(r, 0.0) for r in rets]
        dd = sqrt(sum(x * x for x in neg) / len(rets))
        sortino = mean(rets) / dd if dd > 0 else None
    streak = best = 0
    for p in pnls:
        streak = streak + 1 if p < 0 else 0
        best = max(best, streak)
    exposure = None
    if period_start and period_end and period_end > period_start:
        held = sum(((min(t.exit_time, period_end) - max(t.entry_time, period_start)).total_seconds() for t in trades), 0.0)
        exposure = round(max(0.0, held) / (period_end - period_start).total_seconds(), 6)
    comm = sum((t.commission for t in trades), ZERO)
    swap = sum((t.swap for t in trades), ZERO)
    spread = sum((t.spread_cost for t in trades), ZERO)
    warnings: list[str] = []
    if n == 0:
        warnings.append("No closed trades yet: no performance figure can be computed.")
    elif n < MIN_TRADES_VERY_SMALL:
        warnings.append(f"Only {n} closed trades (< {MIN_TRADES_VERY_SMALL}): the figures are anecdotal, not evidence.")
    elif n < MIN_TRADES_FOR_SIGNIFICANCE:
        warnings.append(f"Only {n} closed trades (< {MIN_TRADES_FOR_SIGNIFICANCE}): not statistically significant.")
    return {
        "trade_count": n,
        "win_rate": (len(wins) / n) if n else None,
        "profit_factor": float(gains / lost) if lost > 0 else None,
        "expectancy": _q(sum(pnls, ZERO) / n) if n else None,
        "net_profit": _q(sum(pnls, ZERO)),
        "average_win": _q(gains / len(wins)) if wins else None,
        "average_loss": _q(-lost / len(losses)) if losses else None,
        "max_drawdown_amount": _q(mdd_amt),
        "max_drawdown": float(mdd_frac),
        "sharpe_per_trade": round(sharpe, 4) if sharpe is not None else None,
        "sortino_per_trade": round(sortino, 4) if sortino is not None else None,
        "ratio_method": "per-trade returns (net P&L / equity before trade), not annualised, risk-free 0; Sharpe uses the "
                        "sample standard deviation, Sortino the downside deviation with target 0",
        "exposure": exposure,
        "max_consecutive_losses": best,
        "average_slippage": str((sum((t.slippage for t in trades), ZERO) / n).quantize(D("0.00001"))) if n else None,
        "total_commission": _q(comm),
        "total_swap": _q(swap),
        "total_spread_cost": _q(spread),
        "total_costs": _q(comm - swap + spread),
        "final_equity": _q(initial_equity + sum(pnls, ZERO)),
        "warnings": warnings,
    }
