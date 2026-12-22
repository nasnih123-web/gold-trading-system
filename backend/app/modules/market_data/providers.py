"""Market data provider architecture (mission section 4.1).

* `MarketDataProvider` - one adapter per source. It only translates the source's documented API into `ProviderQuote`s
  and raises typed errors; it never decides failover, never sleeps and never touches the database.
* `ProviderHealth` - per-provider state: status, last success / error, consecutive failures, latency, back-off and
  rate-limit windows. Persisted by the caller (table market_provider_states) so it survives restarts.
* `ProviderRegistry` - priority-ordered providers per symbol. `fetch(symbols)` asks providers in priority order,
  skips ones that are NOT_CONFIGURED, disabled, backing off or rate-limited, catches every exception (one provider
  failing never crashes the caller), applies exponential back-off, honours Retry-After, and fails over to the next
  provider for the symbols still missing. Each returned quote names the provider and every attempt is reported.

Status vocabulary: NOT_CONFIGURED (key / account missing - the honest default), DISABLED (owner switched it off),
CONNECTED (last call succeeded), DEGRADED (last call failed, retrying), BACKOFF (waiting before the next retry),
RATE_LIMITED (the source said slow down), ERROR (configuration or authentication error that retrying will not fix).

The clock is injectable so staleness, back-off and rate-limit windows are tested without sleeping.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

Clock = Callable[[], datetime]


def utcnow() -> datetime:
    return datetime.now(UTC)


class ProviderError(RuntimeError):
    """Transient failure (network, 5xx, malformed payload): retried with back-off."""


class ProviderAuthError(ProviderError):
    """Key rejected / account not permitted (401/403): retrying will not help until the owner fixes the key."""


class RateLimited(ProviderError):
    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class NotConfigured(ProviderError):
    pass


@dataclass(frozen=True)
class ProviderQuote:
    symbol: str  # GTS symbol (XAUUSD, IR-GOLD18, ...)
    provider_id: str
    provider_symbol: str  # the source's own code (XAU/USD, XAU_USD, 18ayar ...)
    source_timestamp: datetime | None  # when the source says the price was valid (UTC-aware) - None if not given
    received_timestamp: datetime  # when GTS received it (UTC-aware)
    provenance: str = "REAL"
    delivery: str = "UNKNOWN"  # REALTIME | DELAYED | SNAPSHOT | UNKNOWN
    bid: Decimal | None = None
    ask: Decimal | None = None
    last: Decimal | None = None
    volume: Decimal | None = None
    unit: str | None = None  # price unit, e.g. "USD per troy ounce", "IRR per gram of 18k gold"
    currency: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("source_timestamp", "received_timestamp"):
            v = getattr(self, name)
            if v is not None and v.tzinfo is None:
                raise ValueError(f"{name} must be timezone-aware (UTC)")

    @property
    def mid(self) -> Decimal | None:
        if self.bid is not None and self.ask is not None:
            return (self.bid + self.ask) / 2
        return self.last

    @property
    def spread(self) -> Decimal | None:
        if self.bid is not None and self.ask is not None:
            return self.ask - self.bid
        return None

    def valid(self) -> tuple[bool, str | None]:
        if self.bid is not None and self.ask is not None:
            if self.bid <= 0 or self.ask <= 0:
                return False, "non-positive bid/ask"
            if self.ask < self.bid:
                return False, "ask < bid"
        elif self.last is None or self.last <= 0:
            return False, "no positive price"
        if self.source_timestamp is not None and self.source_timestamp > self.received_timestamp + timedelta(seconds=60):
            return False, "source timestamp is in the future"
        return True, None


class MarketDataProvider:
    """Base adapter. Subclasses set the class attributes and implement `_fetch`."""

    id: str = "base"
    name: str = "base"
    market: str = "GLOBAL"  # GLOBAL | IRAN
    requires_key: bool = True
    delivery: str = "UNKNOWN"
    terms_url: str | None = None
    docs_url: str | None = None
    attribution: str | None = None
    symbol_map: dict[str, str] = {}

    def __init__(self, api_key: str | None = None, *, options: dict[str, Any] | None = None,
                 http: Any = None, clock: Clock = utcnow) -> None:
        self.api_key = api_key
        self.options = options or {}
        self.http = http  # an httpx.Client (tests pass one with a MockTransport)
        self.clock = clock
        custom = self.options.get("symbol_map")
        if isinstance(custom, dict):
            self.symbol_map = {**self.symbol_map, **{str(k): str(v) for k, v in custom.items() if v}}

    # -- configuration -------------------------------------------------------------------------------------------
    def missing_configuration(self) -> list[str]:
        return ["API key"] if self.requires_key and not self.api_key else []

    def configured(self) -> bool:
        return not self.missing_configuration()

    def supports(self, symbol: str) -> bool:
        return symbol in self.symbol_map

    def symbols(self) -> list[str]:
        return sorted(self.symbol_map)

    def describe(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "market": self.market, "requires_key": self.requires_key,
                "delivery": self.delivery, "symbols": self.symbols(), "docs_url": self.docs_url,
                "terms_url": self.terms_url, "attribution": self.attribution,
                "missing_configuration": self.missing_configuration()}

    # -- data ----------------------------------------------------------------------------------------------------
    def fetch_quotes(self, symbols: list[str]) -> list[ProviderQuote]:
        if not self.configured():
            raise NotConfigured(f"{self.name}: missing {', '.join(self.missing_configuration())}")
        wanted = [s for s in symbols if self.supports(s)]
        if not wanted:
            return []
        return self._fetch(wanted)

    def _fetch(self, symbols: list[str]) -> list[ProviderQuote]:  # pragma: no cover - abstract
        raise NotImplementedError

    def _client(self) -> Any:
        if self.http is None:
            import httpx

            self.http = httpx.Client(timeout=float(self.options.get("timeout_s", 10.0)),
                                     headers={"User-Agent": "GoldTradingSystem/1.x (+desktop; personal use)"})
        return self.http

    def _get(self, url: str, **kw: Any) -> Any:
        """GET with the error mapping every adapter shares: 401/403 auth, 429 rate limit, 5xx transient."""
        import httpx

        try:
            r = self._client().get(url, **kw)
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.name}: network error {type(exc).__name__}") from exc
        if r.status_code in (401, 403):
            raise ProviderAuthError(f"{self.name}: HTTP {r.status_code} (key rejected or plan does not include this data)")
        if r.status_code == 429:
            ra = r.headers.get("Retry-After")
            raise RateLimited(f"{self.name}: HTTP 429", float(ra) if ra and ra.replace(".", "", 1).isdigit() else None)
        if r.status_code >= 500:
            raise ProviderError(f"{self.name}: HTTP {r.status_code}")
        if r.status_code >= 400:
            raise ProviderError(f"{self.name}: HTTP {r.status_code}")
        try:
            return r.json()
        except ValueError as exc:
            raise ProviderError(f"{self.name}: response is not JSON") from exc


# ---------------------------------------------------------------------------------------------------- health
@dataclass
class ProviderHealth:
    provider_id: str
    status: str = "NOT_CONFIGURED"
    enabled: bool = True
    last_attempt_at: datetime | None = None
    last_success_at: datetime | None = None
    last_error: str | None = None
    last_error_at: datetime | None = None
    consecutive_failures: int = 0
    next_retry_at: datetime | None = None
    rate_limited_until: datetime | None = None
    last_latency_ms: int | None = None
    total_calls: int = 0
    total_failures: int = 0

    def as_json(self) -> dict[str, Any]:
        d = asdict(self)
        for k, v in d.items():
            if isinstance(v, datetime):
                d[k] = v.isoformat()
        return d

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> ProviderHealth:
        kw = dict(d)
        for k in ("last_attempt_at", "last_success_at", "last_error_at", "next_retry_at", "rate_limited_until"):
            if kw.get(k):
                kw[k] = datetime.fromisoformat(kw[k])
        return cls(**{k: v for k, v in kw.items() if k in cls.__dataclass_fields__})


BACKOFF_BASE_SECONDS = 5.0
BACKOFF_MAX_SECONDS = 900.0
AUTH_ERROR_RETRY_SECONDS = 3600.0
DEFAULT_RATE_LIMIT_SECONDS = 60.0


def backoff_seconds(failures: int) -> float:
    """Exponential back-off: 5 s, 10 s, 20 s ... capped at 15 min. Deterministic (no jitter) so it is testable."""
    if failures <= 0:
        return 0.0
    return float(min(BACKOFF_MAX_SECONDS, BACKOFF_BASE_SECONDS * (2 ** (failures - 1))))


@dataclass
class Attempt:
    provider_id: str
    # OK | EMPTY | SKIPPED_NOT_CONFIGURED | SKIPPED_DISABLED | SKIPPED_BACKOFF | SKIPPED_RATE_LIMIT | ERROR | AUTH_ERROR
    # | RATE_LIMITED
    outcome: str
    symbols: list[str]
    detail: str | None = None
    latency_ms: int | None = None


@dataclass
class FetchResult:
    quotes: dict[str, ProviderQuote]
    attempts: list[Attempt]
    missing: list[str]
    rejected: list[dict[str, Any]] = field(default_factory=list)


class ProviderRegistry:
    def __init__(self, providers: Iterable[MarketDataProvider], health: dict[str, ProviderHealth] | None = None,
                 clock: Clock = utcnow, priority: dict[str, list[str]] | None = None) -> None:
        self.providers: dict[str, MarketDataProvider] = {p.id: p for p in providers}
        self.order = list(self.providers)  # registration order is the default priority
        self.priority = priority or {}  # per-symbol override: {"XAUUSD": ["oanda", "twelvedata"]}
        self.clock = clock
        self.health: dict[str, ProviderHealth] = health or {}
        for pid, p in self.providers.items():
            h = self.health.setdefault(pid, ProviderHealth(pid))
            if not p.configured():
                h.status = "NOT_CONFIGURED"
            elif not h.enabled:
                h.status = "DISABLED"
            elif h.status == "NOT_CONFIGURED":
                h.status = "DEGRADED" if h.consecutive_failures else "CONFIGURED"

    def providers_for(self, symbol: str) -> list[MarketDataProvider]:
        ids = self.priority.get(symbol) or self.order
        ids = [i for i in ids if i in self.providers] + [i for i in self.order if i not in ids]
        return [self.providers[i] for i in ids if self.providers[i].supports(symbol)]

    def _skip_reason(self, p: MarketDataProvider, now: datetime) -> str | None:
        h = self.health[p.id]
        if not p.configured():
            h.status = "NOT_CONFIGURED"
            return "SKIPPED_NOT_CONFIGURED"
        if not h.enabled:
            h.status = "DISABLED"
            return "SKIPPED_DISABLED"
        if h.rate_limited_until and now < h.rate_limited_until:
            return "SKIPPED_RATE_LIMIT"
        if h.next_retry_at and now < h.next_retry_at:
            return "SKIPPED_BACKOFF"
        return None

    def _failed(self, h: ProviderHealth, now: datetime, msg: str, kind: str, retry_after: float | None = None) -> None:
        h.consecutive_failures += 1
        h.total_failures += 1
        h.last_error, h.last_error_at = msg[:500], now
        if kind == "RATE_LIMITED":
            wait = retry_after if retry_after is not None else max(DEFAULT_RATE_LIMIT_SECONDS, backoff_seconds(h.consecutive_failures))
            h.rate_limited_until = now + timedelta(seconds=wait)
            h.next_retry_at = h.rate_limited_until
            h.status = "RATE_LIMITED"
        elif kind == "AUTH_ERROR":
            h.next_retry_at = now + timedelta(seconds=AUTH_ERROR_RETRY_SECONDS)
            h.status = "ERROR"
        else:
            h.next_retry_at = now + timedelta(seconds=backoff_seconds(h.consecutive_failures))
            h.status = "BACKOFF" if h.consecutive_failures > 1 else "DEGRADED"

    def fetch(self, symbols: list[str]) -> FetchResult:
        now = self.clock()
        out: dict[str, ProviderQuote] = {}
        attempts: list[Attempt] = []
        rejected: list[dict[str, Any]] = []
        # Group the symbols per provider in priority order; failover = ask the next provider for what is missing.
        pending = list(dict.fromkeys(symbols))
        tried: set[str] = set()
        while pending:
            # first provider (by each symbol's priority) not tried yet that supports at least one pending symbol
            nxt: MarketDataProvider | None = None
            for s in pending:
                for p in self.providers_for(s):
                    if p.id not in tried:
                        nxt = p
                        break
                if nxt:
                    break
            if nxt is None:
                break
            tried.add(nxt.id)
            batch = [s for s in pending if nxt.supports(s)]
            h = self.health[nxt.id]
            skip = self._skip_reason(nxt, now)
            if skip:
                attempts.append(Attempt(nxt.id, skip, batch, h.last_error if skip != "SKIPPED_NOT_CONFIGURED" else
                                        ", ".join(nxt.missing_configuration())))
                continue
            h.last_attempt_at = now
            h.total_calls += 1
            t0 = time.perf_counter()
            try:
                got = nxt.fetch_quotes(batch)
            except RateLimited as exc:
                self._failed(h, now, str(exc), "RATE_LIMITED", exc.retry_after_seconds)
                attempts.append(Attempt(nxt.id, "RATE_LIMITED", batch, str(exc)))
                continue
            except ProviderAuthError as exc:
                self._failed(h, now, str(exc), "AUTH_ERROR")
                attempts.append(Attempt(nxt.id, "AUTH_ERROR", batch, str(exc)))
                continue
            except NotConfigured as exc:
                h.status = "NOT_CONFIGURED"
                attempts.append(Attempt(nxt.id, "SKIPPED_NOT_CONFIGURED", batch, str(exc)))
                continue
            except Exception as exc:  # noqa: BLE001 - any adapter bug is contained here, never propagated
                self._failed(h, now, f"{type(exc).__name__}: {exc}", "ERROR")
                attempts.append(Attempt(nxt.id, "ERROR", batch, f"{type(exc).__name__}: {exc}"[:300]))
                continue
            latency = int((time.perf_counter() - t0) * 1000)
            h.last_latency_ms = latency
            good = 0
            for q in got:
                ok, why = q.valid()
                if q.symbol not in batch:
                    continue
                if not ok:
                    rejected.append({"provider_id": nxt.id, "symbol": q.symbol, "reason": why})
                    continue
                if q.symbol not in out:
                    out[q.symbol] = q
                    good += 1
            h.consecutive_failures = 0
            h.next_retry_at = None
            h.rate_limited_until = None
            h.last_success_at = now
            h.status = "CONNECTED"
            attempts.append(Attempt(nxt.id, "OK" if good else "EMPTY", batch, None, latency))
            pending = [s for s in pending if s not in out]
        return FetchResult(out, attempts, [s for s in symbols if s not in out], rejected)

    def status(self) -> list[dict[str, Any]]:
        return [self.providers[pid].describe() | {"health": self.health[pid].as_json()} for pid in self.order]


def staleness(source_ts: datetime | None, now: datetime, max_age_seconds: float) -> dict[str, Any]:
    """FRESH / STALE / NO_TIMESTAMP / FUTURE - the same rule the risk engine applies before using a quote."""
    if source_ts is None:
        return {"state": "NO_TIMESTAMP", "age_seconds": None, "max_age_seconds": max_age_seconds}
    age = (now - source_ts).total_seconds()
    if age < -60:
        return {"state": "FUTURE", "age_seconds": round(age, 1), "max_age_seconds": max_age_seconds}
    return {"state": "STALE" if age > max_age_seconds else "FRESH", "age_seconds": round(max(age, 0.0), 1),
            "max_age_seconds": max_age_seconds}
