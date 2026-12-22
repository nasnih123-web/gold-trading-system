"""Deterministic DEMO data. Every payload is tagged data_quality=DEMO and is_demo=True.

Prices here are synthetic and must never be presented as real quotes.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import NAMESPACE_URL, uuid5

DEMO_PROVIDER = "demo-synthetic"

INSTRUMENTS = [
    # symbol, name_en, name_fa, market, category, quote, base, synthetic_ref_price
    ("XAUUSD", "Gold Spot / US Dollar", "انس طلا / دلار", "GLOBAL", "SPOT_GOLD", "USD", "XAU", "2650.00"),
    ("XAGUSD", "Silver Spot / US Dollar", "انس نقره / دلار", "GLOBAL", "SPOT_SILVER", "USD", "XAG", "31.00"),
    ("DXY", "US Dollar Index", "شاخص دلار آمریکا", "GLOBAL", "INDEX", "PTS", None, "104.00"),
    ("IR-GOLD18", "18K Gold (per gram)", "طلای ۱۸ عیار (گرم)", "IRAN", "GOLD_18K", "IRR", None, "61000000"),
    ("IR-GOLD24", "24K Gold (per gram)", "طلای ۲۴ عیار (گرم)", "IRAN", "GOLD_24K", "IRR", None, "81300000"),
    ("IR-MELTED", "Melted Gold / Mazaneh (mesghal, 705)", "آب‌شده / مظنه (مثقال، ۷۰۵)", "IRAN", "MELTED_GOLD", "IRR", None, "264000000"),
    ("IR-EMAMI", "Emami Coin", "سکه امامی", "IRAN", "COIN", "IRR", None, "690000000"),
    ("IR-BAHAR", "Bahar Azadi Coin", "سکه بهار آزادی", "IRAN", "COIN", "IRR", None, "640000000"),
    ("IR-HALF", "Half Coin", "نیم‌سکه", "IRAN", "COIN", "IRR", None, "370000000"),
    ("IR-QUARTER", "Quarter Coin", "ربع‌سکه", "IRAN", "COIN", "IRR", None, "225000000"),
    ("IR-GERAMI", "Gerami Coin (1 g)", "سکه گرمی", "IRAN", "COIN", "IRR", None, "120000000"),
    ("IR-USD-FREE", "USD Free Market", "دلار آزاد", "IRAN", "FX", "IRR", "USD", "1050000"),
]


def instrument_id(symbol: str):  # type: ignore[no-untyped-def]
    return uuid5(NAMESPACE_URL, f"gts:instrument:{symbol}")


def list_instruments() -> list[dict]:
    out = []
    for sym, en, fa, market, cat, quote, base, _ in INSTRUMENTS:
        out.append(
            {
                "id": str(instrument_id(sym)),
                "symbol": sym,
                "name": en,
                "name_fa": fa,
                "market": market,
                "category": cat,
                "quote_currency": quote,
                "base_currency": base,
                # Unknown specs stay None - we do not guess broker contract specs.
                "precision": None,
                "contract_size": None,
                "minimum_volume": None,
                "volume_step": None,
                "tick_size": None,
                "source_metadata": {"provider": DEMO_PROVIDER},
                "is_demo": True,
            }
        )
    return out


def quotes(now: datetime | None = None) -> list[dict]:
    now = now or datetime.now(UTC)
    rnd = random.Random(int(now.timestamp()) // 5)  # changes every 5s, reproducible
    out = []
    for sym, *_rest, ref in INSTRUMENTS:
        refd = Decimal(ref)
        drift = Decimal(str(round(rnd.uniform(-0.004, 0.004), 6)))
        last = (refd * (1 + drift)).quantize(Decimal("0.01"))
        spread = (refd * Decimal("0.0002")).quantize(Decimal("0.01"))
        out.append(
            {
                "instrument_id": str(instrument_id(sym)),
                "symbol": sym,
                "provider_id": DEMO_PROVIDER,
                "bid": str(last - spread / 2),
                "ask": str(last + spread / 2),
                "last_price": str(last),
                "change_pct": str((drift * 100).quantize(Decimal("0.01"))),
                "event_timestamp": now.isoformat(),
                "received_timestamp": now.isoformat(),
                "data_quality": "DEMO",
                "is_demo": True,
            }
        )
    return out


def candles(symbol: str, timeframe: str = "H1", count: int = 300) -> list[dict]:
    minutes = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440, "W1": 10080}[timeframe]
    ref = next((Decimal(r[-1]) for r in INSTRUMENTS if r[0] == symbol), Decimal("2650"))
    rnd = random.Random(f"{symbol}:{timeframe}")
    t = datetime(2026, 1, 1, tzinfo=UTC)
    price = float(ref)
    out = []
    for _ in range(count):
        o = price
        c = o * (1 + rnd.gauss(0, 0.0025))
        h = max(o, c) * (1 + abs(rnd.gauss(0, 0.0012)))
        lo = min(o, c) * (1 - abs(rnd.gauss(0, 0.0012)))
        out.append(
            {
                "t": t.isoformat(),
                "o": round(o, 2),
                "h": round(h, 2),
                "l": round(lo, 2),
                "c": round(c, 2),
                "v": rnd.randint(100, 5000),
            }
        )
        price = c
        t += timedelta(minutes=minutes)
    return out
