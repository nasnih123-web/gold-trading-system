"""Time-series helpers: tick -> OHLC aggregation, streaming CSV parsing and incremental validation/hashing.

* All timestamps are UTC-aware. Bars are aligned to UTC: M1..H4 on the epoch grid, D1 at 00:00 UTC, W1 on Monday
  00:00 UTC (ISO week). Local / Tehran / Jalali display is a presentation concern (frontend).
* A bar is built only from ticks inside [open, open + timeframe). The last bar is reported `complete=False` while
  `now` is inside it, so a consumer can never treat an unfinished bar as closed (look-ahead safety).
* `StreamingCsv` parses a large CSV line by line (chunk boundaries may split a line) without holding the file in
  memory. Rows must be in ascending time order; a duplicate or out-of-order timestamp is an error, never re-sorted
  silently. `IncrementalValidator` produces the same report as `store.validate` without keeping the candles.
"""

from __future__ import annotations

import csv
import hashlib
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.modules.backtesting.csv_import import CsvError, _parse_dt, zone
from app.modules.backtesting.engine import Candle
from app.modules.market_data.store import TF_MINUTES, _spans_weekend

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MONDAY = datetime(1970, 1, 5, tzinfo=UTC)  # first Monday after the epoch


def bar_open(t: datetime, timeframe: str) -> datetime:
    if t.tzinfo is None:
        raise ValueError("timestamp must be timezone-aware")
    t = t.astimezone(UTC)
    if timeframe == "W1":
        weeks = (t - MONDAY) // timedelta(weeks=1)
        return MONDAY + timedelta(weeks=weeks)
    step = timedelta(minutes=TF_MINUTES[timeframe])
    return EPOCH + ((t - EPOCH) // step) * step


@dataclass
class Bar:
    t: datetime
    o: Decimal
    h: Decimal
    lo: Decimal
    c: Decimal
    ticks: int
    complete: bool

    def as_json(self) -> dict[str, Any]:
        return {"t": self.t.isoformat(), "o": str(self.o), "h": str(self.h), "l": str(self.lo), "c": str(self.c),
                "ticks": self.ticks, "complete": self.complete}


def aggregate(ticks: Iterable[tuple[datetime, Decimal]], timeframe: str, now: datetime) -> list[Bar]:
    """OHLC from (timestamp, price) pairs. Ticks after `now` are ignored (never use the future)."""
    if timeframe not in TF_MINUTES:
        raise ValueError(f"unknown timeframe {timeframe}")
    bars: dict[datetime, Bar] = {}
    for t, p in sorted((x for x in ticks if x[0] <= now), key=lambda x: x[0]):
        k = bar_open(t, timeframe)
        b = bars.get(k)
        if b is None:
            bars[k] = Bar(k, p, p, p, p, 1, True)
        else:
            b.h, b.lo, b.c, b.ticks = max(b.h, p), min(b.lo, p), p, b.ticks + 1
    out = [bars[k] for k in sorted(bars)]
    if out:
        last = out[-1]
        end = last.t + (timedelta(weeks=1) if timeframe == "W1" else timedelta(minutes=TF_MINUTES[timeframe]))
        last.complete = now >= end
    return out


def gaps(bars: list[Bar], timeframe: str) -> dict[str, Any]:
    step = timedelta(weeks=1) if timeframe == "W1" else timedelta(minutes=TF_MINUTES[timeframe])
    missing: list[list[str]] = []
    weekend = 0
    for a, b in zip(bars, bars[1:], strict=False):
        if b.t - a.t > step:
            ca, cb = Candle(a.t, 0, 0, 0, 0), Candle(b.t, 0, 0, 0, 0)
            if _spans_weekend(ca, cb):
                weekend += 1
            else:
                missing.append([a.t.isoformat(), b.t.isoformat()])
    return {"gaps_total": len(missing) + weekend, "gaps_weekend": weekend, "gaps_other": len(missing),
            "gap_examples": missing[:10]}


# ------------------------------------------------------------------------------------------- streaming CSV import
class StreamingCsv:
    """Feed text chunks with `feed`, then `close`. Yields candles in file order."""

    def __init__(self, source_tz: str = "UTC", max_rows: int = 2_000_000) -> None:
        self.tz = zone(source_tz)
        self.max_rows = max_rows
        self._rest = ""
        self._head: list[str] | None = None
        self._delim: str | None = None
        self._idx: dict[str, int] = {}
        self._i_date: int | None = None
        self._i_time: int | None = None
        self.line_no = 0
        self.rows = 0
        self._last: datetime | None = None

    def _setup(self, line: str) -> None:
        try:
            self._delim = csv.Sniffer().sniff(line, delimiters=",;\t").delimiter
        except csv.Error:
            self._delim = ","
        head = [h.strip().strip("<>").lower() for h in next(csv.reader([line], delimiter=self._delim))]

        def col(*names: str) -> int | None:
            return next((head.index(n) for n in names if n in head), None)

        self._i_date, self._i_time = col("date", "datetime", "time", "timestamp"), col("time")
        if self._i_time == self._i_date:
            self._i_time = None
        idx = {k: col(k, k[0]) for k in ("open", "high", "low", "close")}
        if self._i_date is None or any(v is None for v in idx.values()):
            raise CsvError("header must contain date (and optionally time), open, high, low, close")
        self._idx = {k: v for k, v in idx.items() if v is not None}
        self._head = head

    def _row(self, line: str) -> Candle | None:
        if not line.strip():
            return None
        r = next(csv.reader([line], delimiter=self._delim or ","))
        try:
            ts = r[self._i_date] + (" " + r[self._i_time] if self._i_time is not None else "")  # type: ignore[index]
            o, h, lo, c = (float(r[self._idx[k]]) for k in ("open", "high", "low", "close"))
        except (IndexError, ValueError) as exc:
            raise CsvError(f"line {self.line_no}: {exc}") from exc
        if not (lo <= min(o, c) and h >= max(o, c)):
            raise CsvError(f"line {self.line_no}: inconsistent OHLC (low/high do not bound open/close)")
        t = _parse_dt(ts, self.tz)
        if self._last is not None and t <= self._last:
            kind = "duplicate" if t == self._last else "out-of-order"
            raise CsvError(f"line {self.line_no}: {kind} timestamp {t.isoformat()} (chunked import needs ascending rows)")
        self._last = t
        self.rows += 1
        if self.rows > self.max_rows:
            raise CsvError(f"more than {self.max_rows} rows")
        return Candle(t, o, h, lo, c)

    def _lines(self, text: str, final: bool) -> Iterator[str]:
        buf = self._rest + text
        parts = buf.splitlines(keepends=True)
        self._rest = ""
        if parts and not final and not parts[-1].endswith(("\n", "\r")):
            self._rest = parts.pop()
        for p in parts:
            yield p.rstrip("\r\n")

    def feed(self, text: str, final: bool = False) -> Iterator[Candle]:
        for line in self._lines(text, final):
            self.line_no += 1
            if self._head is None:
                if not line.strip():
                    continue
                self._setup(line.lstrip("\ufeff"))
                continue
            k = self._row(line)
            if k is not None:
                yield k

    def close(self) -> Iterator[Candle]:
        yield from self.feed("", final=True)
        if self._head is None:
            raise CsvError("file has no header")
        if self.rows == 0:
            raise CsvError("file has no data rows")


class IncrementalValidator:
    """Same fields as store.validate(), computed one candle at a time (and the canonical SHA-256 as well)."""

    def __init__(self, timeframe: str) -> None:
        self.tf = timeframe
        self.step = TF_MINUTES[timeframe]
        self.deltas: Counter[int] = Counter()
        self.gaps_weekend = 0
        self.gaps_other = 0
        self.largest = 0
        self.largest_other = 0
        self.examples: list[list[str]] = []
        self.flat = 0
        self.n = 0
        self.prev: Candle | None = None
        self.first: Candle | None = None
        self.sha = hashlib.sha256()

    def add(self, k: Candle) -> None:
        self.sha.update(f"{k.t.isoformat()},{k.o!r},{k.h!r},{k.l!r},{k.c!r}\n".encode())
        self.n += 1
        if self.first is None:
            self.first = k
        if k.o == k.h == k.l == k.c:
            self.flat += 1
        if self.prev is not None:
            d = int((k.t - self.prev.t).total_seconds() // 60)
            self.deltas[d] += 1
            if d > self.step:
                self.largest = max(self.largest, d)
                if _spans_weekend(self.prev, k):
                    self.gaps_weekend += 1
                else:
                    self.gaps_other += 1
                    self.largest_other = max(self.largest_other, d)
                    if len(self.examples) < 10:
                        self.examples.append([self.prev.t.isoformat(), k.t.isoformat()])
        self.prev = k

    def report(self) -> dict[str, Any]:
        modal = self.deltas.most_common(1)[0][0] if self.deltas else None
        warnings: list[str] = []
        if modal is not None and modal != self.step:
            warnings.append(f"Most common bar spacing is {modal} min but the declared timeframe is {self.tf} ({self.step} min).")
        if self.gaps_other:
            warnings.append(f"{self.gaps_other} gaps that are not weekends (largest {self.largest_other} min).")
        if self.flat and self.flat > 0.05 * self.n:
            warnings.append(f"{self.flat} bars have open = high = low = close (possible missing data).")
        return {"bar_count": self.n, "declared_step_minutes": self.step, "modal_step_minutes": modal,
                "timeframe_matches": modal == self.step if modal is not None else None,
                "gaps_total": self.gaps_weekend + self.gaps_other, "gaps_weekend": self.gaps_weekend,
                "gaps_other": self.gaps_other, "largest_gap_minutes": self.largest, "gap_examples": self.examples,
                "flat_bars": self.flat, "warnings": warnings}

    @property
    def data_sha256(self) -> str:
        return self.sha.hexdigest()
