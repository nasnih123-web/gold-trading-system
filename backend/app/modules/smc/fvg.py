"""Fair Value Gaps (three-candle imbalance).

For three consecutive closed bars a = i-1, b = i, c = i+1:
 * BULLISH FVG when low[c] > high[a]: the gap is [bottom = high[a], top = low[c]].
 * BEARISH FVG when high[c] < low[a]: the gap is [bottom = high[c], top = low[a]].
Gaps smaller than `min_size` (price units, default 0 = any positive gap) are ignored. Anchored at b (index = i),
confirmed when c closes (confirmed_index = i + 1).

State, evaluated on bars after c (k >= i + 2) up to the last closed bar:
 * bullish: MITIGATED from the first bar whose low <= top (price traded back into the gap); FILLED from the first bar
   whose low <= bottom. fill_pct = deepest penetration / gap size (0..100).
 * bearish mirrors with highs: MITIGATED when high >= bottom, FILLED when high >= top.
 * otherwise UNFILLED.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.modules.backtesting.engine import Candle
from app.modules.smc.common import Event, ev, iso


def detect_fvg(candles: Sequence[Candle], min_size: float = 0.0, closed_count: int | None = None) -> list[Event]:
    m = len(candles) if closed_count is None else closed_count
    out: list[Event] = []
    for i in range(1, m - 1):
        a, c = candles[i - 1], candles[i + 1]
        if c.l > a.h and c.l - a.h > min_size:
            out.append(ev("fvg", "bullish", i, i + 1, candles, bottom=a.h, top=c.l, size=c.l - a.h))
        elif c.h < a.l and a.l - c.h > min_size:
            out.append(ev("fvg", "bearish", i, i + 1, candles, bottom=c.h, top=a.l, size=a.l - c.h))
    for e in out:
        e["state"] = fvg_state(e, candles, m)
    return out


def fvg_state(e: Event, candles: Sequence[Candle], m: int) -> dict:
    top, bottom, size = e["top"], e["bottom"], e["size"]
    status, mitigated_at, filled_at, depth = "UNFILLED", None, None, 0.0
    for k in range(e["confirmed_index"] + 1, m):
        b = candles[k]
        pen = (top - b.l) if e["direction"] == "bullish" else (b.h - bottom)
        if pen >= 0:
            depth = max(depth, min(pen, size))
            if mitigated_at is None:
                mitigated_at, status = iso(b.t), "MITIGATED"
            if pen >= size:
                filled_at, status = iso(b.t), "FILLED"
                break
    return {"status": status, "mitigated_at": mitigated_at, "filled_at": filled_at,
            "fill_pct": round(100 * depth / size, 4) if size else 0.0}
