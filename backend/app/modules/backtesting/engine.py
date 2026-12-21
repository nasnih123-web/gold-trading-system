"""Deterministic candle backtest engine (Phase 1).

Execution model ("next bar open"):
* Conditions are evaluated on the CLOSE of bar i; the order fills at the OPEN of bar i+1.
* Fill price includes half the spread and the configured slippage, always against the trader.
* Stop-loss / take-profit are checked on every later bar using its high/low. If both are touched
  inside the same bar, the STOP is assumed first (conservative - candle data cannot tell the order).
* Gaps through a stop fill at the bar's open (worse than the stop), never at the stop price.
* One position at a time. Commission is charged per lot per side.
* Money is computed in Decimal; indicators use float.

Nothing here touches a broker. The result says which data it ran on (DEMO or user CSV).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal
from math import isnan

from app.modules.analytics import metrics as M
from app.modules.instruments.contract import Spec, size_position
from app.modules.strategies.rules import StrategyDefinition, compute_series, eval_group

D = Decimal
ENGINE_VERSION = "1.4.0"  # bump whenever fills, costs or sizing change: stored runs record it
CENT = D("0.01")


@dataclass(frozen=True)
class Candle:
    t: datetime
    o: float
    h: float
    l: float  # noqa: E741
    c: float


@dataclass
class BacktestConfig:
    initial_capital: Decimal
    volume_lots: Decimal
    contract_size: Decimal  # units per lot - must come from the user/broker, never guessed
    spread: Decimal  # in price units
    slippage: Decimal  # in price units, per fill
    commission_per_lot: Decimal  # per side
    oos_fraction: float = 0.3  # last 30% of bars = out-of-sample
    monte_carlo_runs: int = 1000
    seed: int = 7
    # Position sizing. "fixed": always volume_lots. "risk": lots so that the stop distance risks risk_pct of
    # current equity, rounded DOWN to lot_step; the trade is SKIPPED (never upsized) when below min_lot.
    sizing: str = "fixed"
    risk_pct: Decimal = Decimal("1")
    min_lot: Decimal = Decimal("0.01")
    lot_step: Decimal = Decimal("0.01")
    max_lot: Decimal = Decimal("100")
    # Optional broker contract details. When tick_size and tick_value are given, P&L uses tick_value/tick_size per
    # 1.0 lot (account currency); otherwise contract_size per price unit. Leverage / margin_rate enable a margin check.
    tick_size: Decimal | None = None
    tick_value: Decimal | None = None
    leverage: Decimal | None = None
    margin_rate: Decimal | None = None
    spec_verified: bool = False

    def spec(self) -> Spec:
        ts, tv = (self.tick_size, self.tick_value) if self.tick_size and self.tick_value else (D(1), self.contract_size)
        return Spec(
            contract_size=self.contract_size,
            tick_size=ts,
            tick_value=tv,
            min_volume=self.min_lot,
            volume_step=self.lot_step,
            max_volume=self.max_lot,
            leverage=self.leverage,
            margin_rate=self.margin_rate,
            spread=self.spread,
            commission_per_lot_side=self.commission_per_lot,
            verified=self.spec_verified,
        )


@dataclass
class Trade:
    direction: str
    entry_index: int
    exit_index: int
    entry_time: datetime
    exit_time: datetime
    entry_price: Decimal
    exit_price: Decimal
    stop_loss: Decimal
    take_profit: Decimal | None
    volume: Decimal
    pnl: Decimal
    commission: Decimal
    exit_reason: str
    segment: str  # IS | OOS


@dataclass
class BacktestResult:
    trades: list[Trade] = field(default_factory=list)
    equity: list[tuple[datetime, Decimal]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    skipped_too_small: int = 0
    skipped_margin: int = 0


def _q(x: float | Decimal) -> Decimal:
    return D(str(x)).quantize(D("0.00001"), rounding=ROUND_HALF_EVEN)


def run_backtest(defn: StrategyDefinition, candles: list[Candle], cfg: BacktestConfig, trade_from: int = 0) -> BacktestResult:
    """Bars before `trade_from` only warm up indicators: no entry fills before that index."""
    res = BacktestResult()
    n = len(candles)
    if n < 50:
        res.warnings.append("Fewer than 50 bars - result is not meaningful.")
    o, h, lo, c = ([getattr(k, f) for k in candles] for f in ("o", "h", "l", "c"))
    s = compute_series(defn, o, h, lo, c)
    atr_s = None
    if defn.stop_loss.type == "atr":
        from app.modules.strategies.rules import atr as _atr

        atr_s = _atr(h, lo, c, defn.stop_loss.period)
    oos_start = int(n * (1 - cfg.oos_fraction)) if 0 < cfg.oos_fraction < 1 else n
    half_spread = cfg.spread / 2
    cash = cfg.initial_capital
    spec = cfg.spec()
    vpu = spec.value_per_price_unit()
    pos: dict | None = None
    pending: str | None = None  # direction to open at next bar's open
    pending_exit = False
    blown_at: datetime | None = None

    def close(i: int, price: Decimal, reason: str) -> None:
        nonlocal cash, pos
        assert pos is not None
        sign = 1 if pos["dir"] == "BUY" else -1
        lots = pos["lots"]
        comm = cfg.commission_per_lot * lots * 2
        pnl = (price - pos["entry"]) * sign * lots * vpu - comm
        cash += pnl
        res.trades.append(
            Trade(
                pos["dir"],
                pos["i"],
                i,
                candles[pos["i"]].t,
                candles[i].t,
                pos["entry"],
                price,
                pos["sl"],
                pos["tp"],
                lots,
                pnl.quantize(CENT),
                comm.quantize(CENT),
                reason,
                "OOS" if pos["i"] >= oos_start else "IS",
            )
        )
        pos = None

    for i in range(n):
        bar = candles[i]
        # 1) fills scheduled on the previous close happen at this bar's open
        if pos is not None and pending_exit:
            px = _q(bar.o) - half_spread - cfg.slippage if pos["dir"] == "BUY" else _q(bar.o) + half_spread + cfg.slippage
            close(i, px, "SIGNAL")
        pending_exit = False
        if pos is None and pending is not None:
            ref_atr = atr_s[i - 1] if atr_s else None
            if defn.stop_loss.type == "atr" and (ref_atr is None or isnan(ref_atr)):
                pending = None
            else:
                buy = pending == "BUY"
                entry = _q(bar.o) + (half_spread + cfg.slippage) * (1 if buy else -1)
                if defn.stop_loss.type == "atr":
                    dist = _q(defn.stop_loss.value * ref_atr)  # type: ignore[operator]
                elif defn.stop_loss.type == "percent":
                    dist = entry * _q(defn.stop_loss.value) / 100
                else:
                    dist = _q(defn.stop_loss.value)
                sl = entry - dist if buy else entry + dist
                tp = None
                if defn.take_profit:
                    tv = defn.take_profit
                    tdist = (
                        dist * _q(tv.value)
                        if tv.type == "r_multiple"
                        else (entry * _q(tv.value) / 100 if tv.type == "percent" else _q(tv.value))
                    )
                    tp = entry + tdist if buy else entry - tdist
                lots: Decimal | None
                if cfg.sizing == "risk":
                    ps = size_position(spec, max(cash, D(0)), entry, sl, cfg.risk_pct) if cash > 0 else None
                    lots = ps.volume if ps else None
                    if ps and ps.status == "INSUFFICIENT_MARGIN":
                        res.skipped_margin += 1
                    elif lots is None:
                        res.skipped_too_small += 1
                else:
                    lots = cfg.volume_lots
                    m = spec.margin(lots, entry)
                    if m is not None and m > cash:
                        res.skipped_margin += 1
                        lots = None
                if lots is not None:
                    pos = {"dir": pending, "i": i, "entry": entry, "sl": sl, "tp": tp, "lots": lots}
                pending = None
        # 2) intrabar stop / target
        if pos is not None:
            hi, low, op = _q(bar.h), _q(bar.l), _q(bar.o)
            if pos["dir"] == "BUY":
                bid_low, bid_high, bid_open = low - half_spread, hi - half_spread, op - half_spread
                if bid_low <= pos["sl"]:
                    close(i, min(pos["sl"], bid_open) - cfg.slippage, "STOP")
                elif pos["tp"] is not None and bid_high >= pos["tp"]:
                    close(i, max(pos["tp"], bid_open) if bid_open >= pos["tp"] else pos["tp"], "TARGET")
            else:
                ask_low, ask_high, ask_open = low + half_spread, hi + half_spread, op + half_spread
                if ask_high >= pos["sl"]:
                    close(i, max(pos["sl"], ask_open) + cfg.slippage, "STOP")
                elif pos["tp"] is not None and ask_low <= pos["tp"]:
                    close(i, min(pos["tp"], ask_open) if ask_open <= pos["tp"] else pos["tp"], "TARGET")
        if blown_at is None and pos is None and cash <= 0:
            blown_at = bar.t
            pending = None
        # 3) evaluate signals on this close for the next bar
        if i < n - 1 and blown_at is None:
            if pos is None:
                if i + 1 < trade_from:
                    pass  # warm-up bars: no entries
                elif eval_group(s, defn.entry_long, i):
                    pending = "BUY"
                elif eval_group(s, defn.entry_short, i):
                    pending = "SELL"
            else:
                g = defn.exit_long if pos["dir"] == "BUY" else defn.exit_short
                opposite = defn.entry_short if pos["dir"] == "BUY" else defn.entry_long
                if eval_group(s, g, i) or eval_group(s, opposite, i):
                    pending_exit = True
        # 4) mark to market
        mtm = cash
        if pos is not None:
            sign = 1 if pos["dir"] == "BUY" else -1
            mtm += (_q(bar.c) - pos["entry"]) * sign * pos["lots"] * vpu
        res.equity.append((bar.t, mtm.quantize(CENT)))
    if pos is not None:
        last = candles[-1]
        px = _q(last.c) - half_spread if pos["dir"] == "BUY" else _q(last.c) + half_spread
        close(n - 1, px, "END_OF_DATA")
        res.equity[-1] = (last.t, cash.quantize(CENT))
    if res.skipped_too_small:
        res.warnings.append(
            f"{res.skipped_too_small} signals skipped: the risk-based size was below the minimum lot "
            f"({cfg.min_lot}). Capital is too small for this stop distance at {cfg.risk_pct}% risk."
        )
    if res.skipped_margin:
        res.warnings.append(f"{res.skipped_margin} signals skipped: required margin exceeded equity (leverage/margin rate).")
    if blown_at is not None:
        res.warnings.append(
            f"Account equity reached zero on {blown_at.isoformat()}: trading stopped. "
            "Position size is too large for this capital (no broker margin/stop-out model is simulated)."
        )
    return res


PERIODS_PER_YEAR = {
    "M1": 252 * 1440,
    "M5": 252 * 288,
    "M15": 252 * 96,
    "M30": 252 * 48,
    "H1": 252 * 24,
    "H4": 252 * 6,
    "D1": 252,
    "W1": 52,
}


def stats(trades: list[Trade]) -> dict:
    pnls = [t.pnl for t in trades]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    wr = M.win_rate(pnls)
    pf = M.profit_factor(pnls)
    ex = M.expectancy(pnls)
    return {
        "total_trades": len(pnls),
        "win_rate": float(wr) if wr is not None else None,
        "loss_rate": (1 - float(wr)) if wr is not None else None,
        "net_profit": str(sum(pnls, D(0))),
        "profit_factor": float(pf) if pf is not None else None,
        "expectancy": str(ex.quantize(CENT)) if ex is not None else None,
        "average_win": str((sum(wins, D(0)) / len(wins)).quantize(CENT)) if wins else None,
        "average_loss": str((sum(losses, D(0)) / len(losses)).quantize(CENT)) if losses else None,
        "average_duration_bars": (sum(t.exit_index - t.entry_index for t in trades) / len(trades)) if trades else None,
    }


def summarize(res: BacktestResult, cfg: BacktestConfig, timeframe: str) -> dict:
    eq = [v for _, v in res.equity]
    rets = [float((eq[i] - eq[i - 1]) / eq[i - 1]) for i in range(1, len(eq)) if eq[i - 1] > 0]
    # An account cannot lose more than it holds once the broker stops it out: floor equity at 0 for drawdown.
    mdd = M.max_drawdown([max(v, D(0)) for v in eq])
    sharpe = M.sharpe_ratio(rets, PERIODS_PER_YEAR.get(timeframe, 252))
    overall = stats(res.trades) | {
        "max_drawdown": float(mdd) if mdd is not None else None,
        "sharpe_ratio": round(sharpe, 3) if sharpe is not None else None,
        "final_equity": str(eq[-1]) if eq else str(cfg.initial_capital),
        "return_pct": float((eq[-1] - cfg.initial_capital) / cfg.initial_capital * 100) if eq else 0.0,
    }
    is_tr = [t for t in res.trades if t.segment == "IS"]
    oos_tr = [t for t in res.trades if t.segment == "OOS"]
    # monthly returns from equity
    monthly: dict[str, Decimal] = {}
    for t, v in res.equity:
        k = t.strftime("%Y-%m")
        monthly[k] = v
    prev = cfg.initial_capital
    month_rows = []
    for k in monthly:
        start = prev
        end = monthly[k]
        month_rows.append({"month": k, "return_pct": float((end - start) / start * 100) if start else None})
        prev = end
    # drawdown curve
    peak = D(0)
    dd_curve = []
    for t, v in res.equity:
        peak = max(peak, v)
        dd_curve.append({"t": t.isoformat(), "drawdown_pct": float((peak - max(v, D(0))) / peak * 100) if peak > 0 else 0.0})
    # Monte Carlo: shuffle trade order, measure max drawdown distribution (real resampling of real trades)
    mc = None
    if len(res.trades) >= 10 and cfg.monte_carlo_runs > 0:
        rnd = random.Random(cfg.seed)  # noqa: S311 - reproducible resampling, not security
        pnls = [t.pnl for t in res.trades]
        dds, finals, ruined = [], [], 0
        for _ in range(cfg.monte_carlo_runs):
            rnd.shuffle(pnls)
            e, curve = cfg.initial_capital, [cfg.initial_capital]
            for p in pnls:
                e += p
                if e <= 0:  # ruin: the path ends, as it would in a real account
                    e = D(0)
                    curve.append(e)
                    ruined += 1
                    break
                curve.append(e)
            dds.append(float(M.max_drawdown(curve) or 0))
            finals.append(float(e))
        dds.sort()
        finals.sort()
        pick = lambda arr, q: arr[min(len(arr) - 1, int(q * len(arr)))]  # noqa: E731
        mc = {
            "runs": cfg.monte_carlo_runs,
            "max_drawdown_p50": pick(dds, 0.5),
            "max_drawdown_p95": pick(dds, 0.95),
            "final_equity_p5": pick(finals, 0.05),
            "final_equity_p50": pick(finals, 0.5),
            "probability_of_loss": sum(1 for f in finals if f < float(cfg.initial_capital)) / len(finals),
            "probability_of_ruin": ruined / cfg.monte_carlo_runs,
        }
    warnings = list(res.warnings)
    if len(res.trades) < M.MIN_TRADES_FOR_SIGNIFICANCE:
        warnings.append(f"Only {len(res.trades)} trades (< {M.MIN_TRADES_FOR_SIGNIFICANCE}): not statistically significant.")
    if oos_tr and is_tr:
        a, b = stats(is_tr), stats(oos_tr)
        if a["profit_factor"] and b["profit_factor"] is not None and b["profit_factor"] < 0.7 * a["profit_factor"]:
            warnings.append("Out-of-sample profit factor is far below in-sample: possible overfitting.")
    return {
        "metrics": overall,
        "in_sample": stats(is_tr),
        "out_of_sample": stats(oos_tr),
        "monthly_returns": month_rows,
        "equity_curve": [{"t": t.isoformat(), "equity": str(v)} for t, v in res.equity],
        "drawdown_curve": dd_curve,
        "monte_carlo": mc,
        "walk_forward": None,  # requires the optimizer (Phase 2); intentionally not faked
        "trades": [
            {
                "direction": t.direction,
                "entry_time": t.entry_time.isoformat(),
                "exit_time": t.exit_time.isoformat(),
                "entry_price": str(t.entry_price),
                "exit_price": str(t.exit_price),
                "stop_loss": str(t.stop_loss),
                "take_profit": str(t.take_profit) if t.take_profit is not None else None,
                "volume": str(t.volume),
                "pnl": str(t.pnl),
                "commission": str(t.commission),
                "exit_reason": t.exit_reason,
                "segment": t.segment,
            }
            for t in res.trades
        ],
        "warnings": warnings,
    }
