"""Iranian gold market model: units, weights, fineness and explicit price conversions (mission section 4.3).

Iranian units are physical-gold units. They are NOT broker LOTs: nothing in this module knows a contract size, and
`convert_price` / `pure_gold_grams` refuse "LOT". A broker CFD (e.g. XAUUSD, 100 oz per lot) is converted only via
its own contract specification in app/modules/instruments/contract.py.

Definitions (each value carries its source; the owner can override a weight per instrument profile):

| Unit          | Gross g      | Fineness | Pure gold g  | Source |
|---------------|--------------|----------|--------------|--------|
| OUNCE_TROY    | 31.1034768   | 1.000*   | 31.1034768   | definition of the troy ounce (LBMA) |
| GRAM_24K      | 1            | 1.000*   | 1            | karat/24 (nominal 24k) |
| GRAM_18K      | 1            | 0.750    | 0.75         | 18/24 |
| MESGHAL_705   | 4.608        | 0.705    | 3.24864      | Tehran market: mazaneh = price of 1 mesghal (4.608 g) of 705 gold (alt 4.6083) |
| COIN_EMAMI    | 8.13598      | 0.900    | 7.322382     | Central Bank coin spec (fa/en Wikipedia "Bahar Azadi Coin") |
| COIN_BAHAR    | 8.13598      | 0.900    | 7.322382     | same spec, old design |
| COIN_HALF     | 4.0665       | 0.900    | 3.65985      | same table |
| COIN_QUARTER  | 2.03325      | 0.900    | 1.829925     | same table |
| COIN_GERAMI   | 1.01         | 0.900    | 0.909        | same table |

(*) "24k" and the ounce are treated as nominal pure gold (fineness 1.000). Real bars are 995-999.9; when a price is
for a specific fineness the owner sets it explicitly. Mesghal weight 4.608 g matches the existing contract-spec
default (GRAMS_PER_UNIT); 4.6083 g is accepted as an override.

Price conversion between two units assumes the same price per gram of PURE gold (that is the definition the market
uses for "مظنه" -> "گرم ۱۸"): price_to = price_from x pure_g(to) / pure_g(from). Example: 18k gram price =
mazaneh / (4.608 x 0.705 / 0.75) = mazaneh / 4.33152 (with 4.6083 g: / 4.33180, the commonly quoted 4.3318).
The intrinsic value of a unit from the global price = XAUUSD / 31.1034768 x pure_g x USD/IRR. Market price minus
intrinsic value is the "bubble" (حباب). Both are analytics, never quotes.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

D = Decimal
TROY_OUNCE_GRAMS = D("31.1034768")
MESGHAL_GRAMS = D("4.608")
MESGHAL_GRAMS_ALT = D("4.6083")
COIN_SOURCE = "https://fa.wikipedia.org/wiki/سکه_بهار_آزادی ; https://en.wikipedia.org/wiki/Bahar_Azadi_Coin"


class IranUnitError(ValueError):
    pass


@dataclass(frozen=True)
class GoldUnit:
    code: str
    name_en: str
    name_fa: str
    gross_grams: Decimal
    fineness: Decimal
    source: str

    @property
    def pure_grams(self) -> Decimal:
        return self.gross_grams * self.fineness

    def as_json(self) -> dict:
        return {"code": self.code, "name_en": self.name_en, "name_fa": self.name_fa, "gross_grams": str(self.gross_grams),
                "fineness": str(self.fineness), "pure_grams": str(self.pure_grams), "source": self.source}


UNITS: dict[str, GoldUnit] = {u.code: u for u in (
    GoldUnit("OUNCE_TROY", "Troy ounce (pure)", "اونس تروا (خالص)", TROY_OUNCE_GRAMS, D(1), "troy ounce definition (LBMA)"),
    GoldUnit("GRAM_24K", "1 g of 24k gold", "یک گرم طلای ۲۴ عیار", D(1), D(1), "karat/24, nominal"),
    GoldUnit("GRAM_18K", "1 g of 18k gold (750)", "یک گرم طلای ۱۸ عیار (۷۵۰)", D(1), D("0.750"), "karat 18/24"),
    GoldUnit("MESGHAL_705", "1 mesghal of 705 gold (mazaneh basis)", "یک مثقال طلای ۷۰۵ (مبنای مظنه)", MESGHAL_GRAMS, D("0.705"),
             "Tehran market convention: mazaneh = price of 4.608 g of 705 gold"),
    GoldUnit("COIN_EMAMI", "Emami coin", "سکه امامی", D("8.13598"), D("0.900"), COIN_SOURCE),
    GoldUnit("COIN_BAHAR", "Bahar Azadi coin (old design)", "سکه بهار آزادی", D("8.13598"), D("0.900"), COIN_SOURCE),
    GoldUnit("COIN_HALF", "Half coin", "نیم‌سکه", D("4.0665"), D("0.900"), COIN_SOURCE),
    GoldUnit("COIN_QUARTER", "Quarter coin", "ربع‌سکه", D("2.03325"), D("0.900"), COIN_SOURCE),
    GoldUnit("COIN_GERAMI", "Gerami (1 g) coin", "سکه گرمی", D("1.01"), D("0.900"), COIN_SOURCE),
)}

# GTS instrument -> the physical unit one price quote refers to. IR-USD-FREE is a currency, not gold.
INSTRUMENT_UNIT: dict[str, str] = {
    "XAUUSD": "OUNCE_TROY", "IR-GOLD18": "GRAM_18K", "IR-GOLD24": "GRAM_24K", "IR-MELTED": "MESGHAL_705",
    "IR-EMAMI": "COIN_EMAMI", "IR-BAHAR": "COIN_BAHAR", "IR-HALF": "COIN_HALF", "IR-QUARTER": "COIN_QUARTER",
    "IR-GERAMI": "COIN_GERAMI",
}


def unit(code: str, gross_override: Decimal | None = None) -> GoldUnit:
    if code.upper() == "LOT":
        raise IranUnitError("LOT is a broker contract unit, not a physical gold unit; use the instrument's contract spec")
    u = UNITS.get(code)
    if u is None:
        raise IranUnitError(f"unknown gold unit {code}")
    if gross_override is not None:
        if gross_override <= 0:
            raise IranUnitError("weight override must be positive")
        u = GoldUnit(u.code, u.name_en, u.name_fa, gross_override, u.fineness, f"owner override of {u.source}")
    return u


def pure_gold_grams(code: str, qty: Decimal = D(1), gross_override: Decimal | None = None) -> Decimal:
    return unit(code, gross_override).pure_grams * qty


def convert_quantity(qty: Decimal, from_code: str, to_code: str) -> Decimal:
    """How many `to` units hold the same pure gold as `qty` `from` units."""
    return qty * unit(from_code).pure_grams / unit(to_code).pure_grams


def convert_price(price: Decimal, from_code: str, to_code: str, *, mesghal_grams: Decimal | None = None) -> Decimal:
    """Price of one `to` unit given the price of one `from` unit, at the same price per gram of pure gold."""
    f = unit(from_code, mesghal_grams if from_code == "MESGHAL_705" else None)
    t = unit(to_code, mesghal_grams if to_code == "MESGHAL_705" else None)
    return price * t.pure_grams / f.pure_grams


def intrinsic_value(code: str, xau_usd: Decimal, usd_irr: Decimal) -> Decimal:
    """IRR value of the pure gold in one unit at the global ounce price and the given USD/IRR rate."""
    if xau_usd <= 0 or usd_irr <= 0:
        raise IranUnitError("prices must be positive")
    return xau_usd / TROY_OUNCE_GRAMS * unit(code).pure_grams * usd_irr


def bubble(market_price: Decimal, code: str, xau_usd: Decimal, usd_irr: Decimal) -> dict[str, str]:
    iv = intrinsic_value(code, xau_usd, usd_irr)
    diff = market_price - iv
    return {"intrinsic_irr": str(iv.quantize(D(1))), "bubble_irr": str(diff.quantize(D(1))),
            "bubble_pct": str((diff / iv * 100).quantize(D("0.01")))}


def table() -> list[dict]:
    return [u.as_json() for u in UNITS.values()]
