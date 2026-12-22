"""Equal highs / lows and liquidity sweeps.

EQUAL HIGHS: two CONSECUTIVE confirmed swing highs whose prices differ by at most `tolerance` x the earlier price
(default 0.0003 = 0.03 %). level = the higher of the two. Anchored at the later swing; confirmed when the later
swing is confirmed. EQUAL LOWS mirror with swing lows (level = the lower).

LIQUIDITY SWEEP: keep every confirmed swing level that has not yet been swept or broken (usable from the bar after
its confirmation). On closed bar k:
 * BEARISH sweep (buy-side liquidity taken) when high[k] > swing-high level and close[k] <= level - the wick went
   through, the close came back. The level is consumed.
 * a close strictly above the level is a break (structure.py), not a sweep; the level is consumed as well.
 * BULLISH sweep (sell-side liquidity taken) mirrors with swing lows.
confirmed_index = k. Only the most recent `max_levels` open levels per side are tracked (default 50).
"""

from __future__ import annotations

from collections.abc import Sequence

from app.modules.backtesting.engine import Candle
from app.modules.smc.common import Event, ev
from app.modules.smc.swings import detect_swings


def detect_equal_levels(candles: Sequence[Candle], n: int = 2, tolerance: float = 0.0003,
                        closed_count: int | None = None) -> list[Event]:
    m = len(candles) if closed_count is None else closed_count
    prev: dict[str, Event] = {}
    out: list[Event] = []
    for s in detect_swings(candles, n, m):
        k = s["kind"]
        p = prev.get(k)
        if p is not None and abs(s["price"] - p["price"]) <= tolerance * abs(p["price"]):
            high = k == "swing_high"
            level = max(s["price"], p["price"]) if high else min(s["price"], p["price"])
            out.append(ev("equal_highs" if high else "equal_lows", "high" if high else "low", s["index"],
                          s["confirmed_index"], candles, level=level, first_index=p["index"], second_index=s["index"]))
        prev[k] = s
    return out


def detect_sweeps(candles: Sequence[Candle], n: int = 2, closed_count: int | None = None,
                  max_levels: int = 50) -> list[Event]:
    m = len(candles) if closed_count is None else closed_count
    swings = detect_swings(candles, n, m)
    by_confirm: dict[int, list[Event]] = {}
    for s in swings:
        by_confirm.setdefault(s["confirmed_index"], []).append(s)
    highs: list[Event] = []
    lows: list[Event] = []
    out: list[Event] = []
    for k in range(m):
        b = candles[k]
        keep: list[Event] = []
        for s in highs:
            if b.h > s["price"]:
                if b.c <= s["price"]:
                    out.append(ev("liquidity_sweep", "bearish", s["index"], k, candles, level=s["price"],
                                  wick_extreme=b.h, close=b.c))
                continue  # consumed (swept or broken)
            keep.append(s)
        highs = keep
        keep = []
        for s in lows:
            if b.l < s["price"]:
                if b.c >= s["price"]:
                    out.append(ev("liquidity_sweep", "bullish", s["index"], k, candles, level=s["price"],
                                  wick_extreme=b.l, close=b.c))
                continue
            keep.append(s)
        lows = keep
        for s in by_confirm.get(k, []):
            (highs if s["kind"] == "swing_high" else lows).append(s)
        highs, lows = highs[-max_levels:], lows[-max_levels:]
    return out
