"""Shared candle helpers for the SMC detectors: closed-bar filtering and deterministic timeframe resampling."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from app.modules.backtesting.engine import Candle
from app.modules.market_data.store import TF_MINUTES
from app.modules.market_data.timeseries import bar_open

Event = dict[str, Any]


def tf_delta(timeframe: str) -> timedelta:
    if timeframe == "W1":
        return timedelta(weeks=1)
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unknown timeframe '{timeframe}'")
    return timedelta(minutes=TF_MINUTES[timeframe])


@dataclass(frozen=True)
class Prepared:
    candles: list[Candle]
    closed_count: int  # candles[:closed_count] are closed as of `as_of`
    timeframe: str
    as_of: datetime | None


def closed_only(candles: Sequence[Candle], timeframe: str, as_of: datetime | None) -> Prepared:
    """A bar is CLOSED when open_time + timeframe <= as_of. With as_of=None every stored bar counts as closed (a
    stored historical dataset). Candles must be in strictly ascending time order."""
    for a, b in zip(candles, candles[1:], strict=False):
        if b.t <= a.t:
            raise ValueError("candles must be in strictly ascending time order")
    if as_of is None:
        return Prepared(list(candles), len(candles), timeframe, None)
    step = tf_delta(timeframe)
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=UTC)
    usable = [c for c in candles if c.t <= as_of]  # bars that had at least opened
    closed = sum(1 for c in usable if c.t + step <= as_of)
    return Prepared(usable, closed, timeframe, as_of)


def resample(candles: Sequence[Candle], src_tf: str, dst_tf: str) -> list[Candle]:
    """Aggregate to a higher timeframe on the UTC grid (store.bar_open). Only COMPLETE destination buckets are kept:
    a bucket is complete when the last source bar inside it closes at or after the bucket end, so a partial H4 bar
    is never presented as closed."""
    src, dst = tf_delta(src_tf), tf_delta(dst_tf)
    if dst < src or (dst_tf != "W1" and dst % src):
        raise ValueError(f"cannot resample {src_tf} to {dst_tf}")
    if dst == src:
        return list(candles)
    out: list[Candle] = []
    cur: list[Candle] = []
    key: datetime | None = None

    def flush() -> None:
        if cur and key is not None and cur[-1].t + src >= key + dst:
            out.append(Candle(key, cur[0].o, max(c.h for c in cur), min(c.l for c in cur), cur[-1].c))

    for c in candles:
        k = bar_open(c.t, dst_tf)
        if k != key:
            flush()
            cur, key = [], k
        cur.append(c)
    flush()
    return out


def iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat()


def ev(kind: str, direction: str | None, index: int, confirmed_index: int, candles: Sequence[Candle], **core: Any) -> Event:
    e: Event = {"kind": kind, "direction": direction, "index": index, "time": iso(candles[index].t),
                "confirmed_index": confirmed_index, "confirmed_at": iso(candles[confirmed_index].t)}
    e.update(core)
    e["state"] = {}
    return e
