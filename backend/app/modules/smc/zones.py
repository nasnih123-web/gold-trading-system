"""Premium / discount and session highs / lows.

PREMIUM / DISCOUNT (dealing range as of a closed bar): range high = the most recent confirmed swing high, range low =
the most recent confirmed swing low (both confirmed at or before the bar). equilibrium = (high + low) / 2. A close
above equilibrium is in PREMIUM, below in DISCOUNT, equal = EQUILIBRIUM. Undefined (null) until one swing of each
type is confirmed or when high <= low. Reported as of the last closed bar plus each change of the dealing range.

SESSION HIGH / LOW: fixed UTC windows (no daylight-saving adjustment - a documented simplification):
ASIA 00:00-09:00, LONDON 07:00-16:00, NEW_YORK 12:00-21:00 UTC. A bar belongs to a session when it opens at or after
the window start and closes at or before the window end. Only available for timeframes <= H1 (a larger bar cannot be
placed inside one window) and for timestamps stored in UTC. A session is reported once the window has ended
(confirmed at the first closed bar opening at/after the window end, or the bar that closes exactly at the end);
the session in progress is reported only in provisional mode, flagged provisional.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, time, timedelta

from app.modules.backtesting.engine import Candle
from app.modules.smc.common import Event, ev, tf_delta
from app.modules.smc.swings import detect_swings

SESSIONS = {"ASIA": (time(0), time(9)), "LONDON": (time(7), time(16)), "NEW_YORK": (time(12), time(21))}


def premium_discount(candles: Sequence[Candle], n: int = 2, closed_count: int | None = None) -> dict:
    m = len(candles) if closed_count is None else closed_count
    hi = lo = None
    ranges: list[Event] = []
    swings = detect_swings(candles, n, m)
    for s in swings:
        if s["kind"] == "swing_high":
            hi = s
        else:
            lo = s
        if hi and lo and hi["price"] > lo["price"]:
            eq = (hi["price"] + lo["price"]) / 2
            ranges.append(ev("dealing_range", None, s["index"], s["confirmed_index"], candles, high=hi["price"],
                             low=lo["price"], equilibrium=eq, high_index=hi["index"], low_index=lo["index"]))
    current = None
    if ranges and m:
        r = ranges[-1]
        c = candles[m - 1].c
        zone = "PREMIUM" if c > r["equilibrium"] else "DISCOUNT" if c < r["equilibrium"] else "EQUILIBRIUM"
        current = {"high": r["high"], "low": r["low"], "equilibrium": r["equilibrium"], "close": c, "zone": zone,
                   "as_of": candles[m - 1].t.isoformat(),
                   "position_pct": round(100 * (c - r["low"]) / (r["high"] - r["low"]), 4)}
    return {"current": current, "ranges": ranges}


def session_levels(candles: Sequence[Candle], timeframe: str, closed_count: int | None = None,
                   provisional: bool = False, source_timezone: str = "UTC") -> dict:
    step = tf_delta(timeframe)
    if step > timedelta(hours=1):
        return {"available": False, "reason": f"timeframe {timeframe} is larger than H1", "sessions": []}
    if source_timezone != "UTC":
        return {"available": False, "reason": "timestamps are not stored in UTC", "sessions": []}
    m = len(candles) if closed_count is None else closed_count
    usable = len(candles) if provisional else m
    groups: dict[tuple[str, str], list[int]] = {}
    for i in range(usable):
        t = candles[i].t
        for name, (a, b) in SESSIONS.items():
            start = datetime.combine(t.date(), a, tzinfo=t.tzinfo)
            end = datetime.combine(t.date(), b, tzinfo=t.tzinfo)
            if t >= start and t + step <= end:
                groups.setdefault((t.date().isoformat(), name), []).append(i)
    out: list[Event] = []
    for (day, name), idx in sorted(groups.items(), key=lambda kv: (kv[1][0], kv[0][1])):
        end = datetime.combine(candles[idx[0]].t.date(), SESSIONS[name][1], tzinfo=candles[idx[0]].t.tzinfo)
        confirm = None
        for j in range(idx[-1], m):
            if candles[j].t + step >= end and (candles[j].t >= end or j == idx[-1] and candles[j].t + step == end):
                confirm = j
                break
        hi_i = max(idx, key=lambda i: (candles[i].h, -i))
        lo_i = min(idx, key=lambda i: (candles[i].l, i))
        if confirm is None and not provisional:
            continue
        e = ev("session_range", None, idx[0], confirm if confirm is not None else idx[-1], candles, session=name, date=day,
               high=candles[hi_i].h, low=candles[lo_i].l, high_index=hi_i, low_index=lo_i, bars=len(idx),
               provisional=confirm is None)
        out.append(e)
    out.sort(key=lambda e: (e["confirmed_index"], e["index"], e["session"]))
    return {"available": True, "reason": None, "sessions": out, "windows_utc": {k: [str(a), str(b)] for k, (a, b) in
                                                                              SESSIONS.items()}}
