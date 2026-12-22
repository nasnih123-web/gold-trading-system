"""Order Blocks (documented heuristic formation rule).

Formation: for every structure break (BOS or CHoCH, see structure.py) confirmed at bar k that broke a swing anchored
at bar s:
 * BULLISH OB (bullish break): the LAST bearish candle (close < open) in bars [s, k-1]; zone = [low, high] of that
   candle (full range, wicks included).
 * BEARISH OB (bearish break): the LAST bullish candle (close > open) in [s, k-1]; zone = [low, high].
If no such candle exists, no OB is formed. Anchored at the OB candle; confirmed_index = k (it is only known once
the break has closed).

State on bars after k:
 * bullish: INVALIDATED on the first close strictly below the zone low; MITIGATED (first touch) when a bar's low <=
   zone high before invalidation; else ACTIVE.
 * bearish mirrors: INVALIDATED on a close strictly above the zone high; MITIGATED when high >= zone low.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.modules.backtesting.engine import Candle
from app.modules.smc.common import Event, ev, iso
from app.modules.smc.structure import detect_structure


def detect_order_blocks(candles: Sequence[Candle], n: int = 2, closed_count: int | None = None) -> list[Event]:
    m = len(candles) if closed_count is None else closed_count
    out: list[Event] = []
    for br in detect_structure(candles, n, m):
        if br["kind"] not in ("bos", "choch"):
            continue
        s, k, bull = br["broken_swing_index"], br["confirmed_index"], br["direction"] == "bullish"
        idx = None
        for j in range(k - 1, s - 1, -1):
            cj = candles[j]
            if (bull and cj.c < cj.o) or (not bull and cj.c > cj.o):
                idx = j
                break
        if idx is None:
            continue
        cb = candles[idx]
        e = ev("order_block", "bullish" if bull else "bearish", idx, k, candles, bottom=cb.l, top=cb.h,
               formed_by=br["kind"], break_index=k)
        e["state"] = ob_state(e, candles, m)
        out.append(e)
    out.sort(key=lambda e: (e["confirmed_index"], e["index"]))
    return out


def ob_state(e: Event, candles: Sequence[Candle], m: int) -> dict:
    status, mitigated_at, invalidated_at = "ACTIVE", None, None
    for k in range(e["confirmed_index"] + 1, m):
        b = candles[k]
        if e["direction"] == "bullish":
            if b.c < e["bottom"]:
                status, invalidated_at = "INVALIDATED", iso(b.t)
                break
            if mitigated_at is None and b.l <= e["top"]:
                status, mitigated_at = "MITIGATED", iso(b.t)
        else:
            if b.c > e["top"]:
                status, invalidated_at = "INVALIDATED", iso(b.t)
                break
            if mitigated_at is None and b.h >= e["bottom"]:
                status, mitigated_at = "MITIGATED", iso(b.t)
    return {"status": status, "mitigated_at": mitigated_at, "invalidated_at": invalidated_at}
