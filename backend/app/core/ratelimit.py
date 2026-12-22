"""Login rate limiting (Increment 9).

Fixed-window counters per key. Two backends:
* MemoryRateLimiter - process-local, bounded: at most `max_keys` keys (the least recently used are evicted), so a
  flood of distinct emails / addresses cannot grow memory without limit. Correct for one worker (the desktop app).
* DatabaseRateLimiter - counters in table auth_rate_limits, shared by every worker and process (cloud). Each hit is
  one short transaction; expired rows of the key are reset in place and stale rows pruned periodically.

Keys: "acct:<sha256(email)[:32]>" (failures only, reset on success) and "ip:<address>" (every attempt).
"""

from __future__ import annotations

import hashlib
import threading
import time
from collections import OrderedDict
from datetime import timedelta
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.base import utcnow


def account_key(email: str) -> str:
    return "acct:" + hashlib.sha256(email.lower().encode()).hexdigest()[:32]


def ip_key(ip: str) -> str:
    return "ip:" + ip[:64]


class RateLimiter(Protocol):
    def count(self, key: str, window_s: int) -> int: ...
    def hit(self, key: str, window_s: int) -> int: ...
    def reset(self, key: str) -> None: ...


class MemoryRateLimiter:
    def __init__(self, max_keys: int = 10_000) -> None:
        self.max_keys = max_keys
        self._data: OrderedDict[str, tuple[float, int]] = OrderedDict()
        self._lock = threading.Lock()

    def _live(self, key: str, window_s: int, now: float) -> tuple[float, int]:
        start, n = self._data.get(key, (now, 0))
        if now - start >= window_s:
            start, n = now, 0
        return start, n

    def count(self, key: str, window_s: int) -> int:
        with self._lock:
            return self._live(key, window_s, time.monotonic())[1]

    def hit(self, key: str, window_s: int) -> int:
        now = time.monotonic()
        with self._lock:
            start, n = self._live(key, window_s, now)
            self._data[key] = (start, n + 1)
            self._data.move_to_end(key)
            while len(self._data) > self.max_keys:
                self._data.popitem(last=False)
            return n + 1

    def reset(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)

    def __len__(self) -> int:
        return len(self._data)


class DatabaseRateLimiter:
    PRUNE_EVERY = 200

    def __init__(self, db: Session) -> None:
        self.db = db

    def count(self, key: str, window_s: int) -> int:
        from app.models import AuthRateLimit

        row = self.db.get(AuthRateLimit, key)
        if row is None:
            return 0
        start = row.window_start if row.window_start.tzinfo else row.window_start.replace(tzinfo=utcnow().tzinfo)
        return 0 if utcnow() - start >= timedelta(seconds=window_s) else int(row.count)

    def hit(self, key: str, window_s: int) -> int:
        from app.models import AuthRateLimit

        now = utcnow()
        for _ in range(3):
            row = self.db.scalar(select(AuthRateLimit).where(AuthRateLimit.key == key).with_for_update())
            if row is None:
                try:
                    with self.db.begin_nested():
                        self.db.add(AuthRateLimit(key=key, window_start=now, count=1))
                        self.db.flush()
                    self.db.commit()
                    self._maybe_prune(window_s)
                    return 1
                except IntegrityError:
                    continue  # another worker created it: retry as an update
            start = row.window_start if row.window_start.tzinfo else row.window_start.replace(tzinfo=now.tzinfo)
            if now - start >= timedelta(seconds=window_s):
                row.window_start, row.count = now, 1
            else:
                row.count = int(row.count) + 1
            n = int(row.count)
            self.db.commit()
            return n
        raise RuntimeError("rate limiter contention")

    def reset(self, key: str) -> None:
        from app.models import AuthRateLimit

        self.db.execute(delete(AuthRateLimit).where(AuthRateLimit.key == key))
        self.db.commit()

    def _maybe_prune(self, window_s: int) -> None:
        from app.models import AuthRateLimit

        if pysecure_random() % self.PRUNE_EVERY == 0:
            self.db.execute(delete(AuthRateLimit).where(AuthRateLimit.window_start < utcnow() - timedelta(seconds=window_s * 2)))
            self.db.commit()


def pysecure_random() -> int:
    import secrets

    return secrets.randbelow(1 << 30)


_memory: MemoryRateLimiter | None = None


def limiter_for(db: Session, settings: Settings) -> RateLimiter:
    global _memory
    if settings.rate_limit_backend == "database":
        return DatabaseRateLimiter(db)
    if _memory is None or _memory.max_keys != settings.rate_limit_memory_max_keys:
        _memory = MemoryRateLimiter(settings.rate_limit_memory_max_keys)
    return _memory


def reset_memory() -> None:
    global _memory
    _memory = None
