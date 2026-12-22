"""Broker-agnostic contract maths. Every number comes from the owner's contract specification; nothing is assumed.

Money is Decimal. Value of a price move for 1.0 lot = (move / tick_size) * tick_value * fx, where tick_value is in
`tick_value_currency` and fx converts it into the account currency. When the two currencies differ and no explicit
conversion rate is given, nothing is computed (CURRENCY_CONVERSION_REQUIRED) - the owner's rule for KNOWN_ISSUES #14.
Volumes are always rounded DOWN to the volume step and are never raised to reach the minimum.

Units (KNOWN_ISSUES #20/#32): `unit` says what one unit of volume is: LOT (broker lot of contract_size units),
GRAM, MESGHAL (Iranian market mesghal = 4.608 g unless the profile overrides grams_per_unit), OUNCE (troy) or COIN
(one coin; its gold weight is only known when the owner enters grams_per_unit).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import ROUND_FLOOR, Decimal
from typing import Any, Literal

D = Decimal
REQUIRED_FOR_SIZING = ("tick_size", "tick_value", "min_volume", "volume_step")
REQUIRED_FOR_MARGIN = ("contract_size",)

Status = Literal[
    "OK", "BELOW_MIN_VOLUME", "INSUFFICIENT_MARGIN", "INCOMPLETE_SPEC", "INVALID_INPUT", "CURRENCY_CONVERSION_REQUIRED"
]
Verification = Literal["UNVERIFIED", "USER_VERIFIED", "PROVIDER_VERIFIED"]
VERIFIED_STATES = ("USER_VERIFIED", "PROVIDER_VERIFIED")
UNITS = ("LOT", "GRAM", "MESGHAL", "COIN", "OUNCE")
GRAMS_PER_UNIT: dict[str, Decimal] = {"GRAM": D(1), "MESGHAL": D("4.608"), "OUNCE": D("31.1034768")}


class UnitError(ValueError):
    pass


def grams_per(unit: str, override: Decimal | None = None) -> Decimal:
    if override:
        return override
    if unit in GRAMS_PER_UNIT:
        return GRAMS_PER_UNIT[unit]
    raise UnitError(f"grams per {unit} unknown: enter grams_per_unit for this instrument profile")


def convert_units(qty: Decimal, from_unit: str, to_unit: str, from_grams: Decimal | None = None,
                  to_grams: Decimal | None = None) -> Decimal:
    """Convert a gold quantity between weight-based units. LOT has no weight and cannot be converted here."""
    if "LOT" in (from_unit, to_unit):
        raise UnitError("LOT is a broker contract unit; convert through contract_size instead")
    return qty * grams_per(from_unit, from_grams) / grams_per(to_unit, to_grams)


@dataclass(frozen=True)
class Spec:
    contract_size: Decimal | None = None
    tick_size: Decimal | None = None
    tick_value: Decimal | None = None
    min_volume: Decimal | None = None
    volume_step: Decimal | None = None
    max_volume: Decimal | None = None
    leverage: Decimal | None = None
    margin_rate: Decimal | None = None
    spread: Decimal | None = None
    commission_per_lot_side: Decimal | None = None
    swap_long: Decimal | None = None  # per 1.0 volume per night, in tick_value_currency; negative = cost
    swap_short: Decimal | None = None
    verified: bool = False
    verification: str | None = None  # UNVERIFIED | USER_VERIFIED | PROVIDER_VERIFIED (derived from `verified` if None)
    unit: str = "LOT"
    account_currency: str | None = None
    tick_value_currency: str | None = None  # None = same as account currency
    fx_rate: Decimal | None = None  # 1 tick_value_currency = fx_rate account_currency (explicit, never assumed)
    fx_source: str | None = None

    @property
    def verification_state(self) -> str:
        if self.verification:
            return self.verification
        return "USER_VERIFIED" if self.verified else "UNVERIFIED"

    @property
    def is_verified(self) -> bool:
        return self.verification_state in VERIFIED_STATES

    @property
    def cross_currency(self) -> bool:
        return bool(self.tick_value_currency and self.account_currency and self.tick_value_currency != self.account_currency)

    def conversion_missing(self) -> bool:
        if self.tick_value_currency and not self.account_currency:
            return True  # cannot tell whether a conversion is needed
        return self.cross_currency and not self.fx_rate

    def missing(self, fields: tuple[str, ...] = REQUIRED_FOR_SIZING) -> list[str]:
        return [f for f in fields if getattr(self, f) in (None, D(0))]

    def value_per_price_unit(self) -> Decimal:
        """Account-currency P&L of a 1.0 price-unit move on 1.0 volume unit (converted with the explicit rate)."""
        assert self.tick_size and self.tick_value
        if self.conversion_missing():
            raise UnitError("CURRENCY_CONVERSION_REQUIRED")
        fx = self.fx_rate if self.cross_currency and self.fx_rate else D(1)
        return self.tick_value * fx / self.tick_size

    def margin(self, volume: Decimal, price: Decimal) -> Decimal | None:
        if not self.contract_size:
            return None
        notional = volume * self.contract_size * price
        if self.margin_rate:
            return notional * self.margin_rate
        if self.leverage:
            return notional / self.leverage
        return None


@dataclass
class PositionSize:
    status: Status
    verification: str
    volume: Decimal | None
    risk_budget: Decimal | None
    loss_per_lot_at_stop: Decimal | None  # incl. spread and round-trip commission
    risk_at_volume: Decimal | None
    risk_pct_at_volume: Decimal | None
    risk_pct_at_min_volume: Decimal | None  # what the smallest allowed trade would risk (informative only)
    margin_required: Decimal | None
    missing_fields: list[str]
    reasons: list[str]
    volume_unit: str = "LOT"
    conversion: dict | None = None  # {"from", "to", "rate", "source"} when a cross-currency rate was applied
    approvable: bool = False  # True only for OK + verified spec + no unresolved currency question

    def as_json(self) -> dict:
        return {k: (dec_str(v) if isinstance(v, Decimal) else v) for k, v in asdict(self).items()}


def dec_str(v: Decimal) -> str:
    """Plain decimal string without exponent or trailing zeros (0.0900000000 -> 0.09, 1E+2 -> 100)."""
    return f"{v.normalize():f}"


def floor_to_step(x: Decimal, step: Decimal) -> Decimal:
    return (x / step).to_integral_value(rounding=ROUND_FLOOR) * step


def size_position(
    spec: Spec, equity: Decimal, entry: Decimal, stop: Decimal, risk_pct: Decimal, include_costs: bool = True,
    notional_fx: Decimal | None = None, notional_fx_known: bool = False,
) -> PositionSize:
    """notional_fx converts the instrument's quote currency into the account currency for margin (Increment 1, R14).
    When notional_fx_known is False the legacy assumption (quote currency = tick value currency) is used and stated."""
    ver = spec.verification_state
    empty: dict[str, Any] = dict(
        volume=None,
        risk_budget=None,
        loss_per_lot_at_stop=None,
        risk_at_volume=None,
        risk_pct_at_volume=None,
        risk_pct_at_min_volume=None,
        margin_required=None,
    )
    missing = spec.missing()
    if missing:
        return PositionSize(
            "INCOMPLETE_SPEC",
            "UNVERIFIED",
            missing_fields=missing,
            reasons=["Contract specification is incomplete; no volume is computed."],
            **empty,
        )
    if spec.conversion_missing():
        return PositionSize(
            "CURRENCY_CONVERSION_REQUIRED",
            ver,
            missing_fields=["fx_rate" if spec.account_currency else "account_currency"],
            reasons=[
                f"Tick value is in {spec.tick_value_currency} but the account is in "
                f"{spec.account_currency or 'an unknown currency'}: "
                "an explicit conversion rate is required. Nothing is computed or approved without it."
            ],
            volume_unit=spec.unit,
            **empty,
        )
    if equity <= 0 or entry <= 0 or stop <= 0 or entry == stop or not (D(0) < risk_pct <= D(100)):
        return PositionSize(
            "INVALID_INPUT",
            ver,
            missing_fields=[],
            reasons=["Equity, entry and stop must be positive, entry ≠ stop, 0 < risk% ≤ 100."],
            **empty,
        )
    vpu = spec.value_per_price_unit()
    loss = abs(entry - stop) * vpu
    if include_costs:
        loss += (spec.spread or D(0)) * vpu + 2 * (spec.commission_per_lot_side or D(0))
    budget = equity * risk_pct / 100
    assert spec.min_volume and spec.volume_step
    min_risk_pct = (spec.min_volume * loss / equity * 100).quantize(D("0.01"))
    vol = floor_to_step(budget / loss, spec.volume_step)
    if spec.max_volume:
        vol = min(vol, floor_to_step(spec.max_volume, spec.volume_step))
    reasons: list[str] = []
    conv = None
    if spec.cross_currency:
        conv = {"from": spec.tick_value_currency, "to": spec.account_currency, "rate": dec_str(spec.fx_rate or D(0)),
                "source": spec.fx_source}
        reasons.append(f"Converted {spec.tick_value_currency}->{spec.account_currency} at the explicit rate {conv['rate']}.")
    if not spec.is_verified:
        reasons.append("Contract specification is UNVERIFIED: confirm it against the broker before relying on this.")
    elif ver == "USER_VERIFIED":
        reasons.append("USER_VERIFIED: confirmed by the owner, not cross-checked by a broker or data provider.")
    unit = spec.unit
    if vol < spec.min_volume:
        reasons.append(f"The risk budget allows {vol} {unit}, below the minimum {spec.min_volume}. Not upsized.")
        return PositionSize("BELOW_MIN_VOLUME", ver, None, budget, loss, None, None, min_risk_pct, None, [], reasons,
                            unit, conv)
    margin = spec.margin(vol, entry)
    if notional_fx_known:
        if margin is not None and notional_fx is None:
            margin = None
            reasons.append("Margin not checked: no explicit FX rate from the instrument's quote currency to the account currency.")
        elif margin is not None and notional_fx is not None:
            margin = margin * notional_fx
    elif margin is not None and spec.cross_currency and spec.fx_rate:
        margin = margin * spec.fx_rate  # legacy: notional in the quote currency = tick value currency (assumption stated)
    if margin is None:
        if not any(r.startswith("Margin not checked") for r in reasons):
            reasons.append("Margin not checked: contract size and leverage/margin rate are needed.")
    elif margin > equity:
        reasons.append(f"Required margin {margin.quantize(D('0.01'))} exceeds equity {equity}.")
        return PositionSize("INSUFFICIENT_MARGIN", ver, None, budget, loss, None, None, min_risk_pct, margin, [], reasons,
                            unit, conv)
    risk = vol * loss
    return PositionSize(
        "OK", ver, vol, budget, loss, risk, (risk / equity * 100).quantize(D("0.01")), min_risk_pct, margin, [], reasons,
        unit, conv, approvable=spec.is_verified,
    )
