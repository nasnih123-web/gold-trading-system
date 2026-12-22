"""News and economic-calendar normalization (mission section 5).

* `NewsItem` / `CalendarEvent` are the normalized shapes every source adapter returns. Times are UTC-aware.
* `classify` assigns gold-relevant categories (FOMC, FED, CPI, PCE, NFP, UNEMPLOYMENT, GDP, RATES, INFLATION, USD,
  PPI, and IRAN_FX / IRAN_GOLD / IRAN_ECONOMY for Persian news) from the title with documented keyword rules.
* `impact_for` is GTS's own documented heuristic (HIGH: FOMC/rate decisions, CPI, NFP, PCE, GDP; MEDIUM: PPI,
  unemployment-only, JOLTS, retail sales; LOW: the rest). It is not a vendor's importance score and says so.
* Duplicate detection: an exact key (canonical URL, else source + normalized title + publication date) and a
  near-duplicate key (normalized title) used across sources within 48 hours.
* Freshness: an item is NEW only when its publication time is within the freshness window (default 6 h) and in the
  past. Items without a publication time are UNDATED and items dated in the future are FUTURE_DATED - neither is ever
  shown as new. Ingest time never makes an old item new.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

CATEGORIES = ("FOMC", "FED", "CPI", "PCE", "NFP", "UNEMPLOYMENT", "GDP", "RATES", "INFLATION", "USD", "PPI",
              "IRAN_FX", "IRAN_GOLD", "IRAN_ECONOMY", "OTHER")
IMPACTS = ("HIGH", "MEDIUM", "LOW")
FRESH_WINDOW = timedelta(hours=6)
NEAR_DUP_WINDOW = timedelta(hours=48)

_RULES: list[tuple[re.Pattern[str], tuple[str, ...]]] = [
    (re.compile(r"\bfomc\b|federal open market", re.I), ("FOMC", "FED", "RATES")),
    (re.compile(r"federal reserve|\bfed\b|powell", re.I), ("FED",)),
    (re.compile(r"consumer price index|\bcpi\b", re.I), ("CPI", "INFLATION")),
    (re.compile(r"personal income and outlays|\bpce\b|personal consumption expenditures? price", re.I), ("PCE", "INFLATION")),
    (re.compile(r"employment situation|non-?farm|payrolls?", re.I), ("NFP", "UNEMPLOYMENT")),
    (re.compile(r"unemployment|jobless", re.I), ("UNEMPLOYMENT",)),
    (re.compile(r"gross domestic product|\bgdp\b", re.I), ("GDP",)),
    (re.compile(r"interest rate|rate decision|policy rate", re.I), ("RATES",)),
    (re.compile(r"producer price|\bppi\b", re.I), ("PPI", "INFLATION")),
    (re.compile(r"inflation", re.I), ("INFLATION",)),
    (re.compile(r"\bdollar\b|\bdxy\b|\busd\b", re.I), ("USD",)),
    # Persian (normalized text): inflation, interest rate, exchange rate / dollar, gold / coin, central bank / economy
    (re.compile(r"تورم"), ("INFLATION",)),
    (re.compile(r"نرخ بهره|سود بانکی"), ("RATES",)),
    (re.compile(r"نرخ ارز|دلار|(?<!\w)ارز(?!\w)"), ("IRAN_FX", "USD")),
    (re.compile(r"طلا|سکه|مظنه"), ("IRAN_GOLD",)),
    (re.compile(r"بانک مرکزی|اقتصاد|بورس|نقدینگی"), ("IRAN_ECONOMY",)),
]
_HIGH = {"FOMC", "CPI", "NFP", "PCE", "GDP"}
_MEDIUM_TITLE = re.compile(r"job openings|jolts|retail sales|producer price|\bppi\b", re.I)


def normalize_text(s: str) -> str:
    """Casefold + NFKC + Arabic->Persian letters, without ZWNJ, diacritics, punctuation or repeated spaces."""
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("ي", "ی").replace("ك", "ک").replace("ة", "ه").replace("\u200c", " ").replace("\u200f", "").replace("\u200e", "")
    s = "".join(ch for ch in s if not unicodedata.category(ch).startswith("M"))
    s = re.sub(r"[^\w\s]", " ", s.casefold())
    return re.sub(r"\s+", " ", s).strip()


def classify(title: str, extra: str = "") -> list[str]:
    text = normalize_text(f"{title} {extra}")
    raw = f"{title} {extra}"
    out: list[str] = []
    for pat, cats in _RULES:
        if pat.search(raw) or pat.search(text):
            out.extend(c for c in cats if c not in out)
    if "FOMC" not in out and re.search(r"rate decision", raw, re.I):
        out.append("RATES")
    return out or ["OTHER"]


def impact_for(categories: list[str], title: str = "") -> str:
    if _HIGH & set(categories) or ("RATES" in categories and re.search(r"decision|announcement|statement", title, re.I)):
        return "HIGH"
    if _MEDIUM_TITLE.search(title) or "UNEMPLOYMENT" in categories or "PPI" in categories:
        return "MEDIUM"
    return "LOW"


_TRACKING = re.compile(r"^(utm_|fbclid$|gclid$|mc_|ref$|ref_src$)", re.I)


def canonical_url(url: str | None) -> str | None:
    if not url:
        return None
    try:
        p = urlsplit(url.strip())
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.netloc:
        return None
    q = urlencode([(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not _TRACKING.match(k)])
    path = quote(unquote(p.path), safe="/%:@-._~!$&'()*+,;=") or "/"
    if len(path) > 1:
        path = path.rstrip("/")
    host = p.netloc.lower().removeprefix("www.")
    return urlunsplit(("https", host, path, q, ""))


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


@dataclass
class NewsItem:
    source_id: str
    source_name: str
    title: str
    url: str | None
    published_at: datetime | None
    summary: str | None = None
    language: str | None = None
    attribution: str | None = None
    trust: str = "UNRATED"  # OFFICIAL | PUBLISHER | STATE_MEDIA | AGGREGATOR | UNRATED
    provenance: str = "REAL"
    categories: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.published_at is not None and self.published_at.tzinfo is None:
            raise ValueError("published_at must be timezone-aware")
        if not self.categories:
            self.categories = classify(self.title, self.summary or "")

    @property
    def dedupe_key(self) -> str:
        cu = canonical_url(self.url)
        if cu:
            return sha("url|" + cu)
        day = self.published_at.date().isoformat() if self.published_at else "undated"
        return sha(f"title|{self.source_id}|{normalize_text(self.title)}|{day}")

    @property
    def title_key(self) -> str:
        return sha(normalize_text(self.title))


@dataclass
class CalendarEvent:
    source_id: str
    external_id: str
    title: str
    scheduled_at: datetime
    country: str | None = None
    currency: str | None = None
    time_precision: str = "EXACT"  # EXACT | DATE_ONLY
    tentative: bool = False
    actual: str | None = None
    forecast: str | None = None
    previous: str | None = None
    unit: str | None = None
    impact: str | None = None
    impact_source: str = "GTS_HEURISTIC"  # or PROVIDER
    categories: list[str] = field(default_factory=list)
    provenance: str = "REAL"
    source_url: str | None = None
    attribution: str | None = None

    def __post_init__(self) -> None:
        if self.scheduled_at.tzinfo is None:
            raise ValueError("scheduled_at must be timezone-aware")
        if not self.categories:
            self.categories = classify(self.title)
        if not self.impact:
            self.impact = impact_for(self.categories, self.title)


def freshness(published_at: datetime | None, now: datetime, window: timedelta = FRESH_WINDOW) -> str:
    """NEW | RECENT | OLD | UNDATED | FUTURE_DATED. Only NEW is ever highlighted as new."""
    if published_at is None:
        return "UNDATED"
    if published_at > now + timedelta(minutes=5):
        return "FUTURE_DATED"
    age = now - published_at
    if age <= window:
        return "NEW"
    if age <= timedelta(days=2):
        return "RECENT"
    return "OLD"
