"""Broker-agnostic contract maths. Every number comes from the owner's contract specification; nothing is assumed.

Money is Decimal. Value of a price move for 1.0 lot = (move / tick_size) * tick_value (tick_value is in the
account currency). Volumes are always rounded DOWN to the volume step and are never raised to reach the minimum.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import ROUND_FLOOR, Decimal
from typing import Literal

D = Decimal
REQUIRED_FOR_SIZING = ("tick_size", "tick_value", "min_volume", "volume_step")
REQUIRED_FOR_MARGIN = ("contract_size",)

Status = Literal["OK", "BELOW_MIN_VOLUME", "INSUFFICIENT_MARGIN", "INCOMPLETE_SPEC", "INVALID_INPUT"]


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
    verified: bool = False

    def missing(self, fields: tuple[str, ...] = REQUIRED_FOR_SIZING) -> list[str]:
        return [f for f in fields if getattr(self, f) in (None, D(0))]

    def value_per_price_unit(self) -> Decimal:
        """Account-currency P&L of a 1.0 price-unit move on 1.0 lot."""
        assert self.tick_size and self.tick_value
        return self.tick_value / self.tick_size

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
    verification: Literal["VERIFIED", "UNVERIFIED"]
    volume: Decimal | None
    risk_budget: Decimal | None
    loss_per_lot_at_stop: Decimal | None  # incl. spread and round-trip commission
    risk_at_volume: Decimal | None
    risk_pct_at_volume: Decimal | None
    risk_pct_at_min_volume: Decimal | None  # what the smallest allowed trade would risk (informative only)
    margin_required: Decimal | None
    missing_fields: list[str]
    reasons: list[str]

    def as_json(self) -> dict:
        return {k: (dec_str(v) if isinstance(v, Decimal) else v) for k, v in asdict(self).items()}


def dec_str(v: Decimal) -> str:
    """Plain decimal string without exponent or trailing zeros (0.0900000000 -> 0.09, 1E+2 -> 100)."""
    return f"{v.normalize():f}"


def floor_to_step(x: Decimal, step: Decimal) -> Decimal:
    return (x / step).to_integral_value(rounding=ROUND_FLOOR) * step


def size_position(
    spec: Spec, equity: Decimal, entry: Decimal, stop: Decimal, risk_pct: Decimal, include_costs: bool = True
) -> PositionSize:
    ver: Literal["VERIFIED", "UNVERIFIED"] = "VERIFIED" if spec.verified else "UNVERIFIED"
    empty = dict(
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
    if not spec.verified:
        reasons.append("Contract specification is UNVERIFIED: confirm it against the broker before relying on this.")
    if vol < spec.min_volume:
        reasons.append(f"The risk budget allows {vol} lots, below the minimum {spec.min_volume}. Not upsized.")
        return PositionSize("BELOW_MIN_VOLUME", ver, None, budget, loss, None, None, min_risk_pct, None, [], reasons)
    margin = spec.margin(vol, entry)
    if margin is None:
        reasons.append("Margin not checked: contract size and leverage/margin rate are needed.")
    elif margin > equity:
        reasons.append(f"Required margin {margin.quantize(D('0.01'))} exceeds equity {equity}.")
        return PositionSize("INSUFFICIENT_MARGIN", ver, None, budget, loss, None, None, min_risk_pct, margin, [], reasons)
    risk = vol * loss
    return PositionSize(
        "OK", ver, vol, budget, loss, risk, (risk / equity * 100).quantize(D("0.01")), min_risk_pct, margin, [], reasons
    )
