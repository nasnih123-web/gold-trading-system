"""Key-gated adapters for documented market-data APIs. None is enabled by default: without the owner's key (and, for
OANDA, account id) every adapter reports NOT_CONFIGURED and makes no network call. The owner has not chosen a
provider (docs/research/MARKET_DATA_PROVIDERS.md compares them); these adapters exist so a choice only needs a key.

Response shapes follow each provider's public documentation (URLs in `docs_url`). They were tested with recorded-shape
HTTP fixtures (provenance FIXTURE), never against the live services - no key was available.

No adapter scrapes a web page. TGJU forbids reuse of its prices (https://www.tgju.org/terms) and is not supported.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from app.modules.market_data.providers import (
    MarketDataProvider,
    ProviderAuthError,
    ProviderError,
    ProviderQuote,
    RateLimited,
)


def _dec(v: Any) -> Decimal | None:
    if v is None or v == "":
        return None
    try:
        d = Decimal(str(v).replace(",", ""))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def _ts_unix(v: Any) -> datetime | None:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    if n <= 0:
        return None
    return datetime.fromtimestamp(n, UTC)


def _ts_rfc3339(s: Any) -> datetime | None:
    """OANDA times carry nanoseconds (2016-06-22T18:41:36.201836422Z); Python keeps microseconds."""
    if not isinstance(s, str) or not s:
        return None
    s = s.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if "." in s:
        head, rest = s.split(".", 1)
        n = 0
        while n < len(rest) and rest[n].isdigit():
            n += 1
        frac, tz = rest[:n], rest[n:]
        s = f"{head}.{frac[:6].ljust(6, '0')}{tz}"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    return dt.astimezone(UTC) if dt.tzinfo else None


class TwelveDataProvider(MarketDataProvider):
    """Twelve Data REST `/quote` (https://twelvedata.com/docs/market-data/quote). Returns OHLC + last close and a
    `last_quote_at` Unix timestamp - no bid/ask, so spread is unknown (quality score says so). Whether XAU/USD is served
    on the free Basic plan is unverified (research §3.1); DXY has no default mapping (not confirmed on any entry plan)."""

    id = "twelvedata"
    name = "Twelve Data"
    market = "GLOBAL"
    delivery = "UNKNOWN"
    docs_url = "https://twelvedata.com/docs/market-data/quote"
    terms_url = "https://twelvedata.com/terms"
    attribution = "Data: Twelve Data"
    symbol_map = {"XAUUSD": "XAU/USD", "XAGUSD": "XAG/USD"}
    base_url = "https://api.twelvedata.com"

    def _fetch(self, symbols: list[str]) -> list[ProviderQuote]:
        now = self.clock()
        out: list[ProviderQuote] = []
        for s in symbols:  # one request per symbol keeps the error mapping per symbol simple (1 credit each)
            code = self.symbol_map[s]
            data = self._get(f"{self.base_url}/quote", params={"symbol": code, "apikey": self.api_key, "timezone": "UTC"})
            if isinstance(data, dict) and data.get("status") == "error":
                c = int(data.get("code") or 0)
                msg = f"Twelve Data error {c}: {str(data.get('message'))[:200]}"
                if c == 429:
                    raise RateLimited(msg, None)
                if c in (401, 403):
                    raise ProviderAuthError(msg)
                raise ProviderError(msg)
            if not isinstance(data, dict):
                raise ProviderError("Twelve Data: unexpected payload")
            out.append(ProviderQuote(
                symbol=s, provider_id=self.id, provider_symbol=code,
                source_timestamp=_ts_unix(data.get("last_quote_at") or data.get("timestamp")),
                received_timestamp=now, provenance="REAL", delivery=self.delivery,
                last=_dec(data.get("close")), volume=_dec(data.get("volume")),
                unit="USD per troy ounce", currency=str(data.get("currency") or "USD"),
                meta={"is_market_open": data.get("is_market_open"), "datetime": data.get("datetime")}))
        return out


class OandaProvider(MarketDataProvider):
    """OANDA v20 `GET /v3/accounts/{accountID}/pricing?instruments=...` with a Bearer token
    (https://developer.oanda.com/rest-live-v20/pricing-ep/). Broker bid/ask for the owner's own account; requires an
    OANDA v20 account (practice or live). Data belongs to the broker - redistribution terms not checked (research)."""

    id = "oanda"
    name = "OANDA v20"
    market = "GLOBAL"
    delivery = "REALTIME"
    docs_url = "https://developer.oanda.com/rest-live-v20/pricing-ep/"
    terms_url = "https://www.oanda.com/region-selector/"
    attribution = "Prices: OANDA (account pricing)"
    symbol_map = {"XAUUSD": "XAU_USD", "XAGUSD": "XAG_USD"}
    URLS = {"practice": "https://api-fxpractice.oanda.com", "live": "https://api-fxtrade.oanda.com"}

    def missing_configuration(self) -> list[str]:
        miss = super().missing_configuration()
        if not self.options.get("account_id"):
            miss.append("account id")
        if self.options.get("environment", "practice") not in self.URLS:
            miss.append("environment (practice|live)")
        return miss

    def _fetch(self, symbols: list[str]) -> list[ProviderQuote]:
        now = self.clock()
        base = self.URLS[self.options.get("environment", "practice")]
        codes = {self.symbol_map[s]: s for s in symbols}
        data = self._get(f"{base}/v3/accounts/{self.options['account_id']}/pricing",
                         params={"instruments": ",".join(codes)}, headers={"Authorization": f"Bearer {self.api_key}"})
        prices = data.get("prices") if isinstance(data, dict) else None
        if not isinstance(prices, list):
            raise ProviderError("OANDA: payload has no 'prices' list")
        out: list[ProviderQuote] = []
        for p in prices:
            sym = codes.get(str(p.get("instrument")))
            if not sym:
                continue
            bids, asks = p.get("bids") or [], p.get("asks") or []
            out.append(ProviderQuote(
                symbol=sym, provider_id=self.id, provider_symbol=str(p.get("instrument")),
                source_timestamp=_ts_rfc3339(p.get("time")), received_timestamp=now, provenance="REAL",
                delivery=self.delivery, bid=_dec(bids[0].get("price")) if bids else None,
                ask=_dec(asks[0].get("price")) if asks else None, unit="USD per troy ounce", currency="USD",
                meta={"tradeable": p.get("status") == "tradeable" or p.get("tradeable") is True,
                      "status": p.get("status")}))
        return out


class NavasanProvider(MarketDataProvider):
    """Navasan web service `GET http://api.navasan.tech/latest/?api_key=...` (https://www.navasan.tech/webserviceguide/).
    Each item: {"value": "...", "change": n, "timestamp": unix, "date": "jalali"}. Free plan updates every 2 hours,
    paid plans "real-time" (research) -> delivery SNAPSHOT.

    Units, stated explicitly (owner must confirm on the first live call): Navasan quotes in TOMAN (the documented
    example magnitudes are Toman); GTS stores Iranian prices in RIAL, so value_irr = value_toman x 10 - option
    `price_unit` ("TOMAN" default | "RIAL"). Codes: 18ayar = one gram of 18k gold, abshodeh = one mesghal of melted
    gold (mazaneh basis), sekkeh/bahar/nim/rob/gerami = one coin, usd_buy/usd_sell = Tehran free-market dollar.
    The docs show http:// only - the key travels unencrypted unless Navasan serves HTTPS (option `base_url`)."""

    id = "navasan"
    name = "Navasan"
    market = "IRAN"
    delivery = "SNAPSHOT"
    docs_url = "https://www.navasan.tech/webserviceguide/"
    terms_url = "https://www.navasan.tech/api"
    attribution = "Data: Navasan (navasan.tech)"
    symbol_map = {"IR-GOLD18": "18ayar", "IR-MELTED": "abshodeh", "IR-EMAMI": "sekkeh", "IR-BAHAR": "bahar",
                  "IR-HALF": "nim", "IR-QUARTER": "rob", "IR-GERAMI": "gerami", "IR-USD-FREE": "usd_sell"}
    UNITS = {"IR-GOLD18": "IRR per gram of 18k (750) gold", "IR-MELTED": "IRR per mesghal of melted gold (705)",
             "IR-EMAMI": "IRR per coin", "IR-BAHAR": "IRR per coin", "IR-HALF": "IRR per coin",
             "IR-QUARTER": "IRR per coin", "IR-GERAMI": "IRR per coin", "IR-USD-FREE": "IRR per USD"}

    def _fetch(self, symbols: list[str]) -> list[ProviderQuote]:
        now = self.clock()
        base = str(self.options.get("base_url") or "http://api.navasan.tech").rstrip("/")
        factor = Decimal(10) if str(self.options.get("price_unit", "TOMAN")).upper() == "TOMAN" else Decimal(1)
        data = self._get(f"{base}/latest/", params={"api_key": self.api_key})
        if not isinstance(data, dict):
            raise ProviderError("Navasan: unexpected payload")
        if "message" in data and len(data) == 1:
            raise ProviderError(f"Navasan: {str(data['message'])[:200]}")
        out: list[ProviderQuote] = []
        for s in symbols:
            code = self.symbol_map[s]
            item = data.get(code)
            if not isinstance(item, dict):
                continue
            val = _dec(item.get("value"))
            bid = ask = last = None
            if s == "IR-USD-FREE":
                buy = data.get("usd_buy")
                bv = _dec(buy.get("value")) if isinstance(buy, dict) else None
                bid = bv * factor if bv is not None else None
                ask = val * factor if val is not None else None
                if bid is None:
                    last, ask = ask, None
            else:
                last = val * factor if val is not None else None
            out.append(ProviderQuote(
                symbol=s, provider_id=self.id, provider_symbol=code, source_timestamp=_ts_unix(item.get("timestamp")),
                received_timestamp=now, provenance="REAL", delivery=self.delivery, bid=bid, ask=ask, last=last,
                unit=self.UNITS[s], currency="IRR",
                meta={"jalali_date": item.get("date"), "change": item.get("change"),
                      "price_unit_assumed": str(self.options.get("price_unit", "TOMAN")).upper(), "factor_to_irr": str(factor)}))
        return out


ADAPTERS: dict[str, type[MarketDataProvider]] = {"oanda": OandaProvider, "twelvedata": TwelveDataProvider,
                                                 "navasan": NavasanProvider}
SECRET_FOR = {"oanda": "oanda_api_token", "twelvedata": "twelvedata_api_key", "navasan": "navasan_api_key"}
