"""Market structure: HH / HL / LH / LL labels, Break of Structure (BOS) and Change of Character (CHoCH).

Labels: each confirmed swing high is compared with the PREVIOUS confirmed swing high: higher -> HH, lower -> LH,
equal -> EQH. Swing lows likewise: higher -> HL, lower -> LL, equal -> EQL. The first swing of each type gets no
label. confirmed_index = the swing's own confirmation bar.

Breaks: walk the closed bars in order, keeping the most recent confirmed, not-yet-broken swing high and swing low
(a swing is usable from bar confirmed_index + 1 onward, so the bar that confirms it cannot also break it). A
bullish break happens on the first bar k whose CLOSE is strictly above that swing high; bearish on a close strictly
below the swing low. A wick through the level is not a break (see liquidity sweeps). Trend state starts UNKNOWN:
 * break against the current trend (bullish break while BEARISH, or bearish while BULLISH) -> CHoCH, trend flips;
 * otherwise (same direction or UNKNOWN) -> BOS, trend set to the break direction.
Each swing level is broken at most once. confirmed_index = k.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.modules.backtesting.engine import Candle
from app.modules.smc.common import Event, ev
from app.modules.smc.swings import detect_swings


def label_swings(swings: list[Event]) -> list[Event]:
    out: list[Event] = []
    last: dict[str, float] = {}
    names = {"swing_high": ("HH", "LH", "EQH"), "swing_low": ("HL", "LL", "EQL")}
    for s in swings:
        k = s["kind"]
        label = None
        if k in last:
            up, down, eq = names[k]
            label = up if s["price"] > last[k] else down if s["price"] < last[k] else eq
        last[k] = s["price"]
        out.append(s | {"label": label, "state": {}})
    return out


def detect_structure(candles: Sequence[Candle], n: int = 2, closed_count: int | None = None) -> list[Event]:
    m = len(candles) if closed_count is None else closed_count
    swings = detect_swings(candles, n, m)
    by_confirm: dict[int, list[Event]] = {}
    for s in swings:
        by_confirm.setdefault(s["confirmed_index"], []).append(s)
    out: list[Event] = list(label_swings(swings))
    trend = "UNKNOWN"
    hi: Event | None = None
    lo: Event | None = None
    for k in range(m):
        c = candles[k].c
        if hi is not None and c > hi["price"]:
            kind = "choch" if trend == "BEARISH" else "bos"
            out.append(ev(kind, "bullish", hi["index"], k, candles, level=hi["price"], broken_swing_index=hi["index"],
                          trend_before=trend))
            trend, hi = "BULLISH", None
        if lo is not None and c < lo["price"]:
            kind = "choch" if trend == "BULLISH" else "bos"
            out.append(ev(kind, "bearish", lo["index"], k, candles, level=lo["price"], broken_swing_index=lo["index"],
                          trend_before=trend))
            trend, lo = "BEARISH", None
        for s in by_confirm.get(k, []):  # usable from k + 1
            if s["kind"] == "swing_high":
                hi = s
            else:
                lo = s
    out.sort(key=lambda e: (e["confirmed_index"], e["index"], e["kind"]))
    return out


def trend_as_of(events: list[Event]) -> str:
    breaks = [e for e in events if e["kind"] in ("bos", "choch")]
    if not breaks:
        return "UNKNOWN"
    return "BULLISH" if breaks[-1]["direction"] == "bullish" else "BEARISH"
