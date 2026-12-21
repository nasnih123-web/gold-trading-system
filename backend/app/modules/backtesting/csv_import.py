"""Parse user-supplied OHLC history (e.g. exported from MetaTrader 5) into candles.

Accepted: comma, semicolon or tab separated; a header row naming date/time/open/high/low/close
(MT5 style <DATE> <TIME> also accepted) or a single datetime column. Timestamps are treated as UTC
unless they carry an offset - the caller must know the broker's server time zone.
"""

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime

from app.modules.backtesting.engine import Candle

_FORMATS = (
    "%Y.%m.%d %H:%M:%S",
    "%Y.%m.%d %H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y.%m.%d",
    "%Y-%m-%d",
    "%Y-%m-%dT%H:%M:%S",
    "%d.%m.%Y %H:%M",
    "%m/%d/%Y %H:%M",
)


class CsvError(ValueError):
    pass


def _parse_dt(s: str) -> datetime:
    s = s.strip()
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        pass
    for f in _FORMATS:
        try:
            return datetime.strptime(s, f).replace(tzinfo=UTC)
        except ValueError:
            continue
    raise CsvError(f"unrecognised timestamp '{s}'")


def parse_csv(text: str, max_rows: int = 200_000) -> list[Candle]:
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        delim = dialect.delimiter
    except csv.Error:
        delim = ","
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    if len(rows) < 2:
        raise CsvError("file has no data rows")
    head = [h.strip().strip("<>").lower() for h in rows[0]]

    def col(*names: str) -> int | None:
        for n in names:
            if n in head:
                return head.index(n)
        return None

    i_date, i_time = col("date", "datetime", "time", "timestamp"), col("time")
    if i_time == i_date:
        i_time = None
    idx = {k: col(k, k[0]) for k in ("open", "high", "low", "close")}
    if i_date is None or any(v is None for v in idx.values()):
        raise CsvError("header must contain date (and optionally time), open, high, low, close")
    out: list[Candle] = []
    for line_no, r in enumerate(rows[1:], start=2):
        if not r or all(not x.strip() for x in r):
            continue
        try:
            ts = r[i_date] + (" " + r[i_time] if i_time is not None else "")
            o, h, lo, c = (float(r[idx[k]]) for k in ("open", "high", "low", "close"))  # type: ignore[index]
        except (IndexError, ValueError) as exc:
            raise CsvError(f"line {line_no}: {exc}") from exc
        if not (lo <= min(o, c) and h >= max(o, c)):
            raise CsvError(f"line {line_no}: inconsistent OHLC (low/high do not bound open/close)")
        out.append(Candle(_parse_dt(ts), o, h, lo, c))
        if len(out) > max_rows:
            raise CsvError(f"more than {max_rows} rows")
    out.sort(key=lambda k: k.t)
    for a, b in zip(out, out[1:], strict=False):
        if a.t == b.t:
            raise CsvError(f"duplicate timestamp {a.t.isoformat()}")
    return out
