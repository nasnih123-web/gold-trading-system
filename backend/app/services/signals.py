"""Strategy engine on data (Phase 2): evaluate a saved strategy version on the last CLOSED bar and record a signal.

Same interpreter and the same stop/target arithmetic as the backtest engine, so a signal here is what the backtest
would have acted on at the next bar's open. Only closed bars are used (no look-ahead). Signals are analysis output:
they place nothing. A paper order can be created from a signal explicitly, with the signal id as idempotency key.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from math import isnan
from typing import Any

from sqlalchemy.orm import Session

from app.models import StrategyVersion, TradingSignal, User
from app.modules.backtesting.engine import Candle
from app.modules.strategies.rules import Condition, Group, StrategyDefinition, atr, compute_series, eval_condition, eval_group
from app.services.notify import notify
from app.services.trading import ensure_instrument

TF_MIN = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440, "W1": 10080}


def _why(series: dict[str, list[float]], g: Group | None, i: int) -> list[str]:
    if g is None:
        return []
    out = []
    for c in [*g.all, *g.any]:
        if eval_condition(series, c, i):
            out.append(_fmt(c))
    return out


def _fmt(c: Condition) -> str:
    return f"{c.left} {c.op} {c.right}"


def evaluate(defn: StrategyDefinition, candles: list[Candle]) -> dict[str, Any]:
    if len(candles) < 2:
        return {"direction": None, "reasons": ["not enough bars"]}
    o, h, lo, c = ([getattr(k, f) for k in candles] for f in ("o", "h", "l", "c"))
    s = compute_series(defn, o, h, lo, c)
    i = len(candles) - 1  # last closed bar
    direction = None
    reasons: list[str] = []
    if eval_group(s, defn.entry_long, i):
        direction, reasons = "BUY", _why(s, defn.entry_long, i)
    elif eval_group(s, defn.entry_short, i):
        direction, reasons = "SELL", _why(s, defn.entry_short, i)
    out: dict[str, Any] = {"direction": direction, "reasons": reasons, "bar_time": candles[i].t, "reference_price": Decimal(str(c[i]))}
    if direction:
        ref = Decimal(str(c[i]))
        sl = defn.stop_loss
        if sl.type == "atr":
            a = atr(h, lo, c, sl.period)[i]
            dist = None if isnan(a) else Decimal(str(round(sl.value * a, 5)))
        elif sl.type == "percent":
            dist = ref * Decimal(str(sl.value)) / 100
        else:
            dist = Decimal(str(sl.value))
        if dist is None:
            out.update(direction=None, reasons=["ATR not available yet (warm-up)"])
            return out
        buy = direction == "BUY"
        out["stop_loss"] = ref - dist if buy else ref + dist
        tp = defn.take_profit
        if tp:
            td = dist * Decimal(str(tp.value)) if tp.type == "r_multiple" else (
                ref * Decimal(str(tp.value)) / 100 if tp.type == "percent" else Decimal(str(tp.value)))
            out["take_profit"] = ref + td if buy else ref - td
    return out


def scan(db: Session, user: User, version: StrategyVersion, symbol: str, timeframe: str, candles: list[Candle],
         data_class: str, store: bool = True) -> dict[str, Any]:
    defn = StrategyDefinition.model_validate(version.definition)
    r = evaluate(defn, candles)
    res: dict[str, Any] = {"symbol": symbol, "timeframe": timeframe, "data_class": data_class, "direction": r["direction"],
                           "reasons": r["reasons"], "bar_time": r["bar_time"].isoformat() if r.get("bar_time") else None,
                           "reference_price": str(r.get("reference_price")) if r.get("reference_price") is not None else None,
                           "stop_loss": str(r["stop_loss"]) if r.get("stop_loss") is not None else None,
                           "take_profit": str(r["take_profit"]) if r.get("take_profit") is not None else None, "id": None}
    if r["direction"] and store:
        inst = ensure_instrument(db, symbol)
        sig = TradingSignal(strategy_id=version.strategy_id, strategy_version_id=version.id, instrument_id=inst.id,
                            direction=r["direction"], entry_price=r["reference_price"], stop_loss=r.get("stop_loss"),
                            take_profit=r.get("take_profit"), timestamp=r["bar_time"],
                            expiration=r["bar_time"] + timedelta(minutes=TF_MIN[timeframe]), reasons=r["reasons"],
                            validation_status="VALID", timeframe=timeframe, bar_time=r["bar_time"], data_class=data_class)
        db.add(sig)
        db.flush()
        res["id"] = str(sig.id)
        notify(db, user, "SIGNAL", f"{r['direction']} signal {symbol} {timeframe} ({data_class})", "; ".join(r["reasons"]),
               data={"signal_id": str(sig.id)})
        db.commit()
    return res
