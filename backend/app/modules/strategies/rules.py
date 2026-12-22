"""Safe, declarative strategy rules.

A strategy definition is plain JSON validated by Pydantic. It is *interpreted* by a fixed set of
indicator and condition functions - nothing is ever passed to eval/exec, and no user code runs.
"""

from __future__ import annotations

from collections.abc import Callable
from math import isnan
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Source = Literal["open", "high", "low", "close"]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Indicator(_M):
    type: Literal["sma", "ema", "rsi", "atr", "highest", "lowest"]
    period: Annotated[int, Field(ge=1, le=1000)]
    source: Source = "close"


Operand = str | float  # an indicator name, a price source, or a constant


class Condition(_M):
    op: Literal["cross_above", "cross_below", "gt", "lt"]
    left: Operand
    right: Operand


class Group(_M):
    all: list[Condition] = Field(default_factory=list)
    any: list[Condition] = Field(default_factory=list)

    @model_validator(mode="after")
    def _non_empty(self) -> Group:
        if not self.all and not self.any:
            raise ValueError("a condition group needs at least one condition")
        return self


class StopLoss(_M):
    type: Literal["atr", "percent", "points"]
    value: Annotated[float, Field(gt=0)]
    period: Annotated[int, Field(ge=1, le=500)] = 14  # ATR period


class TakeProfit(_M):
    type: Literal["r_multiple", "percent", "points"]
    value: Annotated[float, Field(gt=0)]


class TrailingStop(_M):
    """Trailing stop. Updated with each CLOSED bar's extreme and effective from the next bar (no intrabar look-ahead)."""

    type: Literal["atr", "percent", "points"]
    value: Annotated[float, Field(gt=0)]
    period: Annotated[int, Field(ge=1, le=500)] = 14


class StrategyDefinition(_M):
    schema_version: Literal[1] = 1
    indicators: dict[str, Indicator] = Field(default_factory=dict)
    entry_long: Group | None = None
    entry_short: Group | None = None
    exit_long: Group | None = None
    exit_short: Group | None = None
    stop_loss: StopLoss
    take_profit: TakeProfit | None = None
    trailing_stop: TrailingStop | None = None
    exit_after_bars: Annotated[int | None, Field(default=None, ge=1, le=100_000)] = None  # time-based exit

    @model_validator(mode="after")
    def _check(self) -> StrategyDefinition:
        if not self.entry_long and not self.entry_short:
            raise ValueError("define entry_long and/or entry_short")
        names = set(self.indicators) | {"open", "high", "low", "close"}
        for g in (self.entry_long, self.entry_short, self.exit_long, self.exit_short):
            if g is None:
                continue
            for c in [*g.all, *g.any]:
                for side in (c.left, c.right):
                    if isinstance(side, str) and side not in names:
                        raise ValueError(f"unknown operand '{side}'")
                if c.op.startswith("cross") and (isinstance(c.left, float) and isinstance(c.right, float)):
                    raise ValueError("a cross needs at least one series")
        return self


# ---------------------------------------------------------------- indicators (pure python, no deps)
NaN = float("nan")


def sma(x: list[float], n: int) -> list[float]:
    out, s = [NaN] * len(x), 0.0
    for i, v in enumerate(x):
        s += v
        if i >= n:
            s -= x[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def ema(x: list[float], n: int) -> list[float]:
    out, k = [NaN] * len(x), 2 / (n + 1)
    if len(x) < n:
        return out
    prev = sum(x[:n]) / n
    out[n - 1] = prev
    for i in range(n, len(x)):
        prev = x[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def rsi(x: list[float], n: int) -> list[float]:
    """Wilder's RSI."""
    out = [NaN] * len(x)
    if len(x) <= n:
        return out
    gains = losses = 0.0
    for i in range(1, n + 1):
        d = x[i] - x[i - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    ag, al = gains / n, losses / n
    out[n] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    for i in range(n + 1, len(x)):
        d = x[i] - x[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n
        al = (al * (n - 1) + max(-d, 0)) / n
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def atr(h: list[float], lo: list[float], c: list[float], n: int) -> list[float]:
    tr = [h[0] - lo[0]] + [max(h[i] - lo[i], abs(h[i] - c[i - 1]), abs(lo[i] - c[i - 1])) for i in range(1, len(c))]
    out = [NaN] * len(c)
    if len(c) < n:
        return out
    prev = sum(tr[:n]) / n
    out[n - 1] = prev
    for i in range(n, len(c)):
        prev = (prev * (n - 1) + tr[i]) / n
        out[i] = prev
    return out


def rolling(x: list[float], n: int, fn: Callable[[list[float]], float]) -> list[float]:
    """Highest/lowest of the *previous* n bars (excludes the current bar, so breakouts are testable)."""
    out = [NaN] * len(x)
    for i in range(n, len(x)):
        out[i] = fn(x[i - n : i])
    return out


def compute_series(
    defn: StrategyDefinition, o: list[float], h: list[float], lo: list[float], c: list[float]
) -> dict[str, list[float]]:
    base = {"open": o, "high": h, "low": lo, "close": c}
    out: dict[str, list[float]] = dict(base)
    for name, ind in defn.indicators.items():
        src = base[ind.source]
        if ind.type == "sma":
            out[name] = sma(src, ind.period)
        elif ind.type == "ema":
            out[name] = ema(src, ind.period)
        elif ind.type == "rsi":
            out[name] = rsi(src, ind.period)
        elif ind.type == "atr":
            out[name] = atr(h, lo, c, ind.period)
        elif ind.type == "highest":
            out[name] = rolling(src, ind.period, max)
        else:
            out[name] = rolling(src, ind.period, min)
    return out


def _val(series: dict[str, list[float]], operand: Operand, i: int) -> float:
    return float(operand) if not isinstance(operand, str) else series[operand][i]


def eval_condition(series: dict[str, list[float]], c: Condition, i: int) -> bool:
    a, b = _val(series, c.left, i), _val(series, c.right, i)
    if isnan(a) or isnan(b):
        return False
    if c.op == "gt":
        return a > b
    if c.op == "lt":
        return a < b
    if i == 0:
        return False
    pa, pb = _val(series, c.left, i - 1), _val(series, c.right, i - 1)
    if isnan(pa) or isnan(pb):
        return False
    return (pa <= pb and a > b) if c.op == "cross_above" else (pa >= pb and a < b)


def eval_group(series: dict[str, list[float]], g: Group | None, i: int) -> bool:
    if g is None:
        return False
    ok_all = all(eval_condition(series, c, i) for c in g.all) if g.all else True
    ok_any = any(eval_condition(series, c, i) for c in g.any) if g.any else True
    return ok_all and ok_any


TEMPLATES: dict[str, dict] = {
    "EMA Trend Cross": {
        "indicators": {"fast": {"type": "ema", "period": 20}, "slow": {"type": "ema", "period": 50}},
        "entry_long": {"all": [{"op": "cross_above", "left": "fast", "right": "slow"}]},
        "entry_short": {"all": [{"op": "cross_below", "left": "fast", "right": "slow"}]},
        "stop_loss": {"type": "atr", "value": 2.0, "period": 14},
        "take_profit": {"type": "r_multiple", "value": 2.0},
    },
    "RSI Mean Reversion": {
        "indicators": {"rsi": {"type": "rsi", "period": 14}, "trend": {"type": "sma", "period": 200}},
        "entry_long": {
            "all": [{"op": "cross_above", "left": "rsi", "right": 30}, {"op": "gt", "left": "close", "right": "trend"}]
        },
        "exit_long": {"any": [{"op": "gt", "left": "rsi", "right": 65}]},
        "stop_loss": {"type": "atr", "value": 1.5, "period": 14},
        "take_profit": {"type": "r_multiple", "value": 1.5},
    },
    "Donchian Breakout": {
        "indicators": {
            "hi": {"type": "highest", "period": 20, "source": "high"},
            "lo": {"type": "lowest", "period": 20, "source": "low"},
        },
        "entry_long": {"all": [{"op": "gt", "left": "close", "right": "hi"}]},
        "entry_short": {"all": [{"op": "lt", "left": "close", "right": "lo"}]},
        "stop_loss": {"type": "atr", "value": 2.0, "period": 20},
        "take_profit": {"type": "r_multiple", "value": 2.5},
    },
}
