"""News / economic-calendar source adapters and the two feed parsers (RSS 2.0 / Atom, iCalendar).

Sources (none needs scraping; each states its terms, read 2026-12-22):

* fomc (calendar, ENABLED, no network): Federal Reserve FOMC calendar page, transcribed - provenance MANUAL, dates
  only, 2027 dates tentative.
* bls (calendar, DISABLED): BLS .ics feed. "everything that we publish ... is in the public domain" - cite BLS
  (https://www.bls.gov/opub/copyright-information.htm).
* bea (calendar, DISABLED): BEA .ics feed. Citation appreciated; must not suggest BEA endorsement
  (https://www.bea.gov/help/guidelines-for-citing-bea).
* fmp (calendar, NOT_CONFIGURED): Financial Modeling Prep economic calendar, paid plan, key `calendar_api_key`;
  displaying FMP data needs FMP's separate display agreement.
* irna_economy (news, DISABLED): IRNA RSS - "نقل مطالب با ذکر منبع بلامانع است" (reuse permitted with attribution);
  headline + short summary + link only.

"DISABLED" = available, no key needed, but GTS makes no request until the owner enables it on the News page (the owner
has not chosen a news / calendar provider). Official schedules give dates and times only - no consensus forecast.

Parsers are defensive: a DOCTYPE / ENTITY declaration is refused (no XXE / entity expansion), payloads are capped,
HTML is stripped from summaries, and every value is treated as untrusted text.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from typing import Any
from zoneinfo import ZoneInfo

from app.modules.market_data.providers import ProviderAuthError, ProviderError, RateLimited
from app.modules.news.core import CalendarEvent, NewsItem, classify, impact_for

MAX_FEED_BYTES = 3_000_000
NY = ZoneInfo("America/New_York")
TZ_ALIASES = {"US-Eastern": "America/New_York", "US/Eastern": "America/New_York", "Eastern Standard Time": "America/New_York"}


class FeedError(ProviderError):
    pass


def _strip_html(s: str | None, limit: int = 500) -> str | None:
    if not s:
        return None
    t = re.sub(r"<[^>]+>", " ", s)
    t = re.sub(r"\s+", " ", unescape(t)).strip()
    return (t[: limit - 1] + "…") if len(t) > limit else (t or None)


def _guard_xml(raw: bytes) -> None:
    if len(raw) > MAX_FEED_BYTES:
        raise FeedError("feed larger than the 3 MB limit")
    head = raw[:4096].upper()
    if b"<!DOCTYPE" in head or b"<!ENTITY" in raw.upper():
        raise FeedError("feed declares a DOCTYPE/ENTITY - refused (XXE / entity-expansion protection)")


def _parse_date(s: str | None) -> datetime | None:
    if not s:
        return None
    s = s.strip()
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        return None  # a publication time without a zone is not guessed
    return d.astimezone(UTC)


def parse_rss(raw: bytes, source_id: str, source_name: str, attribution: str | None, trust: str) -> list[NewsItem]:
    _guard_xml(raw)
    try:
        root = ET.fromstring(raw)  # noqa: S314 - DOCTYPE/ENTITY refused by _guard_xml first; expat never fetches
    except ET.ParseError as exc:
        raise FeedError(f"malformed XML: {exc}") from exc
    items: list[NewsItem] = []
    atom = "{http://www.w3.org/2005/Atom}"
    channel_lang = (root.findtext("channel/language") or "").strip() or None
    copyright_ = (root.findtext("channel/copyright") or "").strip() or None
    for it in root.iter("item"):
        title = _strip_html(it.findtext("title"), 300)
        if not title:
            continue
        items.append(NewsItem(source_id, source_name, title, (it.findtext("link") or "").strip() or None,
                              _parse_date(it.findtext("pubDate")), _strip_html(it.findtext("description")),
                              channel_lang, attribution or copyright_, trust, "REAL",
                              meta={"guid": (it.findtext("guid") or "").strip()[:500] or None, "feed_copyright": copyright_}))
    for e in root.iter(f"{atom}entry"):
        title = _strip_html(e.findtext(f"{atom}title"), 300)
        if not title:
            continue
        link = e.find(f"{atom}link")
        items.append(NewsItem(source_id, source_name, title, link.get("href") if link is not None else None,
                              _parse_date(e.findtext(f"{atom}published") or e.findtext(f"{atom}updated")),
                              _strip_html(e.findtext(f"{atom}summary")), None, attribution, trust, "REAL"))
    return items


def _unfold(text: str) -> list[str]:
    out: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith((" ", "\t")) and out:
            out[-1] += line[1:]
        else:
            out.append(line)
    return out


def _ics_value(v: str) -> str:
    return v.replace("\\n", " ").replace("\\N", " ").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\").strip()


def _ics_dt(params: dict[str, str], value: str, default_tz: str | None) -> tuple[datetime, str]:
    value = value.strip()
    if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
        d = date(int(value[:4]), int(value[4:6]), int(value[6:8]))
        tz = ZoneInfo(TZ_ALIASES.get(params.get("TZID", ""), params.get("TZID") or default_tz or "UTC"))
        return datetime(d.year, d.month, d.day, tzinfo=tz).astimezone(UTC), "DATE_ONLY"
    m = re.fullmatch(r"(\d{8})T(\d{6})(Z?)", value)
    if not m:
        raise FeedError(f"unrecognised DTSTART {value!r}")
    naive = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
    if m.group(3) == "Z":
        return naive.replace(tzinfo=UTC), "EXACT"
    tzid = params.get("TZID") or default_tz
    if not tzid:
        raise FeedError("floating time without TZID - not guessed")
    return naive.replace(tzinfo=ZoneInfo(TZ_ALIASES.get(tzid, tzid))).astimezone(UTC), "EXACT"


def parse_ics(text: str, source_id: str, *, country: str, currency: str, attribution: str, source_url: str,
              keep: re.Pattern[str] | None = None) -> list[CalendarEvent]:
    if len(text) > MAX_FEED_BYTES:
        raise FeedError("calendar larger than the 3 MB limit")
    lines = _unfold(text)
    default_tz = None
    for ln in lines:
        if ln.startswith(("X-WR-TIMEZONE:", "TZID:")):
            default_tz = TZ_ALIASES.get(ln.split(":", 1)[1].strip(), ln.split(":", 1)[1].strip())
            break
    events: list[CalendarEvent] = []
    cur: dict[str, Any] | None = None
    for ln in lines:
        if ln == "BEGIN:VEVENT":
            cur = {}
        elif ln == "END:VEVENT" and cur is not None:
            if cur.get("SUMMARY") and cur.get("DTSTART") and cur.get("UID"):
                title = _ics_value(cur["SUMMARY"])
                if keep is None or keep.search(title):
                    when, precision = _ics_dt(cur["DTSTART"][0], cur["DTSTART"][1], default_tz)
                    cats = classify(title)
                    events.append(CalendarEvent(source_id, cur["UID"][:200], title, when, country, currency, precision,
                                                False, categories=cats, impact=impact_for(cats, title), provenance="REAL",
                                                source_url=source_url, attribution=attribution))
            cur = None
        elif cur is not None and ":" in ln:
            k, v = ln.split(":", 1)
            name, *ps = k.split(";")
            params = dict(p.split("=", 1) for p in ps if "=" in p)
            if name == "DTSTART":
                cur["DTSTART"] = (params, v)
            elif name in ("SUMMARY", "UID"):
                cur[name] = v.strip()
    return events


# ------------------------------------------------------------------------------------------- sources
class Source:
    id = "base"
    name = "base"
    kind = "news"  # news | calendar
    requires_key = False
    default_enabled = False
    network = True
    url: str | None = None
    terms_url: str | None = None
    attribution: str | None = None
    trust = "UNRATED"

    def __init__(self, api_key: str | None = None, http: Any = None, options: dict[str, Any] | None = None) -> None:
        self.api_key, self.http, self.options = api_key, http, options or {}

    def missing_configuration(self) -> list[str]:
        return ["API key"] if self.requires_key and not self.api_key else []

    def describe(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "kind": self.kind, "requires_key": self.requires_key,
                "default_enabled": self.default_enabled, "network": self.network, "url": self.url,
                "terms_url": self.terms_url, "attribution": self.attribution, "trust": self.trust,
                "missing_configuration": self.missing_configuration()}

    def _client(self) -> Any:
        if self.http is None:
            import httpx

            self.http = httpx.Client(timeout=15.0, follow_redirects=True, headers={
                "User-Agent": "GoldTradingSystem/1.x (personal desktop app; contact via project repository)"})
        return self.http

    def _get(self, url: str, **kw: Any) -> Any:
        import httpx

        try:
            r = self._client().get(url, **kw)
        except httpx.HTTPError as exc:
            raise ProviderError(f"{self.name}: network error {type(exc).__name__}") from exc
        if r.status_code in (401, 403):
            raise ProviderAuthError(f"{self.name}: HTTP {r.status_code}")
        if r.status_code == 429:
            raise RateLimited(f"{self.name}: HTTP 429", None)
        if r.status_code >= 400:
            raise ProviderError(f"{self.name}: HTTP {r.status_code}")
        if len(r.content) > MAX_FEED_BYTES:
            raise FeedError(f"{self.name}: response larger than 3 MB")
        return r

    def news(self, now: datetime) -> list[NewsItem]:
        return []

    def events(self, now: datetime) -> list[CalendarEvent]:
        return []


# FOMC dates transcribed from https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm (page "Last Update:
# December 09, 2026", read 2026-12-22). Second day = decision day. "Each meeting date is tentative until confirmed at
# the meeting immediately preceding it." Release time is not given on that page -> DATE_ONLY.
FOMC_DECISION_DAYS = {
    2026: ["01-28", "03-18", "04-29", "06-17", "07-29", "09-16", "10-28", "12-09"],
    2027: ["01-27", "03-17", "04-28", "06-09", "07-28", "09-15", "10-27", "11-17"],
}
FOMC_SEP = {"2026-03-18", "2026-06-17", "2026-09-16", "2026-12-09", "2027-03-17", "2027-06-09", "2027-09-15", "2027-11-17"}


class FomcSchedule(Source):
    id = "fomc"
    name = "Federal Reserve - FOMC meeting calendar (transcribed)"
    kind = "calendar"
    default_enabled = True
    network = False
    url = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
    terms_url = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
    attribution = "Source: Board of Governors of the Federal Reserve System (dates transcribed 2026-12-22)"
    trust = "OFFICIAL"

    def events(self, now: datetime) -> list[CalendarEvent]:
        out = []
        for year, days in FOMC_DECISION_DAYS.items():
            for md in days:
                d = f"{year}-{md}"
                when = datetime.fromisoformat(d).replace(tzinfo=NY).astimezone(UTC)
                title = "FOMC rate decision (statement)" + (" + Summary of Economic Projections" if d in FOMC_SEP else "")
                out.append(CalendarEvent(self.id, f"fomc-{d}", title, when, "US", "USD", "DATE_ONLY",
                                         tentative=year >= 2027, categories=["FOMC", "FED", "RATES"], impact="HIGH",
                                         provenance="MANUAL", source_url=self.url, attribution=self.attribution))
        return out


class BlsSchedule(Source):
    id = "bls"
    name = "U.S. Bureau of Labor Statistics - release schedule (.ics)"
    kind = "calendar"
    url = "https://www.bls.gov/schedule/news_release/bls.ics"
    terms_url = "https://www.bls.gov/opub/copyright-information.htm"
    attribution = "Source: U.S. Bureau of Labor Statistics"
    trust = "OFFICIAL"
    KEEP = re.compile(r"Consumer Price Index|Employment Situation|Producer Price Index|Job Openings|Employment Cost Index|"
                      r"Import and Export Price|Real Earnings", re.I)

    def events(self, now: datetime) -> list[CalendarEvent]:
        r = self._get(self.url)
        return parse_ics(r.text, self.id, country="US", currency="USD", attribution=self.attribution, source_url=self.url,
                         keep=self.KEEP)


class BeaSchedule(Source):
    id = "bea"
    name = "U.S. Bureau of Economic Analysis - release schedule (.ics)"
    kind = "calendar"
    url = "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics"
    terms_url = "https://www.bea.gov/help/guidelines-for-citing-bea"
    attribution = "Source: U.S. Bureau of Economic Analysis (BEA does not endorse this application)"
    trust = "OFFICIAL"
    KEEP = re.compile(r"Gross Domestic Product|\bGDP\b|Personal Income and Outlays|International Trade in Goods", re.I)

    def events(self, now: datetime) -> list[CalendarEvent]:
        r = self._get(self.url)
        return parse_ics(r.text, self.id, country="US", currency="USD", attribution=self.attribution, source_url=self.url,
                         keep=self.KEEP)


class FmpCalendar(Source):
    """Financial Modeling Prep `GET https://financialmodelingprep.com/stable/economic-calendar?from&to&apikey`.
    Field names (date, country, event, currency, previous, estimate, actual, impact, unit) follow FMP's published
    examples; the docs page read on 2026-12-22 did not show the schema, so the shape is UNVERIFIED until a key exists."""

    id = "fmp"
    name = "Financial Modeling Prep - economic calendar (paid)"
    kind = "calendar"
    requires_key = True
    url = "https://financialmodelingprep.com/stable/economic-calendar"
    terms_url = "https://site.financialmodelingprep.com/developer/docs/stable/economics-calendar"
    attribution = "Data: Financial Modeling Prep"
    trust = "AGGREGATOR"

    def events(self, now: datetime) -> list[CalendarEvent]:
        r = self._get(self.url, params={"from": (now - timedelta(days=7)).date().isoformat(),
                                        "to": (now + timedelta(days=21)).date().isoformat(), "apikey": self.api_key})
        try:
            rows = r.json()
        except ValueError as exc:
            raise FeedError("FMP: response is not JSON") from exc
        if isinstance(rows, dict):
            raise FeedError(f"FMP: {str(rows.get('Error Message') or rows.get('message') or rows)[:200]}")
        out = []
        for x in rows if isinstance(rows, list) else []:
            title = str(x.get("event") or "").strip()
            ds = str(x.get("date") or "").strip()
            if not title or not ds:
                continue
            try:
                when = datetime.fromisoformat(ds.replace(" ", "T")).replace(tzinfo=UTC)  # FMP dates are UTC (unverified)
            except ValueError:
                continue
            cats = classify(title)
            imp = str(x.get("impact") or "").upper()
            def s(v: Any) -> str | None:
                return None if v is None or v == "" else str(v)
            out.append(CalendarEvent(self.id, f"{ds}|{x.get('country')}|{title}"[:200], title, when, s(x.get("country")),
                                     s(x.get("currency")), "EXACT", False, s(x.get("actual")), s(x.get("estimate")),
                                     s(x.get("previous")), s(x.get("unit")),
                                     imp if imp in ("HIGH", "MEDIUM", "LOW") else impact_for(cats, title),
                                     "PROVIDER" if imp in ("HIGH", "MEDIUM", "LOW") else "GTS_HEURISTIC", cats, "REAL",
                                     self.url, self.attribution))
        return out


class RssSource(Source):
    kind = "news"

    def news(self, now: datetime) -> list[NewsItem]:
        assert self.url
        r = self._get(self.url)
        return parse_rss(r.content, self.id, self.name, self.attribution, self.trust)


class IrnaEconomy(RssSource):
    id = "irna_economy"
    name = "IRNA - economy (RSS)"
    url = "https://www.irna.ir/rss/tp/20"
    terms_url = "https://www.irna.ir/rss-help"
    attribution = "منبع: خبرگزاری جمهوری اسلامی (ایرنا) - نقل مطالب با ذکر منبع بلامانع است"
    trust = "STATE_MEDIA"


SOURCES: dict[str, type[Source]] = {s.id: s for s in (FomcSchedule, BlsSchedule, BeaSchedule, FmpCalendar, IrnaEconomy)}
SECRET_FOR = {"fmp": "calendar_api_key"}
