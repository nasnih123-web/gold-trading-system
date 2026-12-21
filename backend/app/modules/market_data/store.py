"""Historical data store helpers: canonical hashing and data-quality validation.

The canonical hash covers the candles exactly as the engine sees them (UTC timestamp + float OHLC repr), so a dataset
read back from PostgreSQL hashes identically to the file it was imported from.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import timedelta
from typing import Any

from app.modules.backtesting.engine import Candle

TF_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440, "W1": 10080}
DATA_CLASSES = ("DEMO", "FIXTURE", "REAL")


def candles_sha256(candles: list[Candle]) -> str:
    h = hashlib.sha256()
    for k in candles:
        h.update(f"{k.t.isoformat()},{k.o!r},{k.h!r},{k.l!r},{k.c!r}\n".encode())
    return h.hexdigest()


def canonical_sha256(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _spans_weekend(a: Candle, b: Candle) -> bool:
    """True if the interval between two bars contains a Saturday (FX/metal markets close at the weekend)."""
    d = a.t
    while d < b.t:
        if d.weekday() == 5:
            return True
        d += timedelta(hours=6)
    return False


def validate(candles: list[Candle], timeframe: str) -> dict:
    step = TF_MINUTES[timeframe]
    deltas = [int((b.t - a.t).total_seconds() // 60) for a, b in zip(candles, candles[1:], strict=False)]
    modal = Counter(deltas).most_common(1)[0][0] if deltas else None
    gaps = [(a, b) for a, b in zip(candles, candles[1:], strict=False) if (b.t - a.t) > timedelta(minutes=step)]
    weekend = [g for g in gaps if _spans_weekend(*g)]
    other = [g for g in gaps if not _spans_weekend(*g)]
    flat = sum(1 for k in candles if k.o == k.h == k.l == k.c)
    warnings: list[str] = []
    if modal is not None and modal != step:
        warnings.append(f"Most common bar spacing is {modal} min but the declared timeframe is {timeframe} ({step} min).")
    if other:
        worst = max(int((b.t - a.t).total_seconds() // 60) for a, b in other)
        warnings.append(f"{len(other)} gaps that are not weekends (largest {worst} min).")
    if flat and flat > 0.05 * len(candles):
        warnings.append(f"{flat} bars have open = high = low = close (possible missing data).")
    return {
        "bar_count": len(candles),
        "declared_step_minutes": step,
        "modal_step_minutes": modal,
        "timeframe_matches": modal == step if modal is not None else None,
        "gaps_total": len(gaps),
        "gaps_weekend": len(weekend),
        "gaps_other": len(other),
        "largest_gap_minutes": max((int((b.t - a.t).total_seconds() // 60) for a, b in gaps), default=0),
        "gap_examples": [[a.t.isoformat(), b.t.isoformat()] for a, b in other[:10]],
        "flat_bars": flat,
        "warnings": warnings,
    }
