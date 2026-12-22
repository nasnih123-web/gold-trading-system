"""Swing highs / lows (fractal pivots).

Definition (length n >= 1): bar i is a SWING HIGH when high[i] > high[j] for every j in [i-n, i-1] (strictly higher
than the n bars before) and high[i] >= high[j] for every j in [i+1, i+n] (not exceeded by the n bars after). A swing
LOW mirrors this with lows. Ties resolve to the earliest bar. The swing becomes known only when bar i+n has closed:
confirmed_index = i + n. Bars without n neighbours on both sides are never swings.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.modules.backtesting.engine import Candle
from app.modules.smc.common import Event, ev


def detect_swings(candles: Sequence[Candle], n: int = 2, closed_count: int | None = None) -> list[Event]:
    if n < 1:
        raise ValueError("swing length must be >= 1")
    m = len(candles) if closed_count is None else closed_count
    out: list[Event] = []
    for i in range(n, m - n):
        h, lo = candles[i].h, candles[i].l
        if all(h > candles[j].h for j in range(i - n, i)) and all(h >= candles[j].h for j in range(i + 1, i + n + 1)):
            out.append(ev("swing_high", "high", i, i + n, candles, price=h))
        if all(lo < candles[j].l for j in range(i - n, i)) and all(lo <= candles[j].l for j in range(i + 1, i + n + 1)):
            out.append(ev("swing_low", "low", i, i + n, candles, price=lo))
    out.sort(key=lambda e: (e["confirmed_index"], e["index"], e["kind"]))
    return out
