"""Canonical data contracts (Pydantic v2). Exported to shared/schemas as JSON Schema.

Rules: money/prices are Decimal; timestamps are timezone-aware UTC; unknown specs are None.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


class Contract(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _utc(v: datetime) -> datetime:
    return v.astimezone(UTC)


class DataQuality(StrEnum):
    REALTIME = "REALTIME"
    DELAYED = "DELAYED"
    STALE = "STALE"
    DEMO = "DEMO"
    UNKNOWN = "UNKNOWN"


class Market(StrEnum):
    GLOBAL = "GLOBAL"
    IRAN = "IRAN"


class Side(StrEnum):
    BUY = "BUY"
    SELL = "SELL"


class ExecutionMode(StrEnum):
    ANALYSIS_ONLY = "ANALYSIS_ONLY"
    SIGNAL = "SIGNAL"
    MANUAL = "MANUAL"
    CONFIRM = "CONFIRM"
    AUTOMATIC = "AUTOMATIC"


class ValidationStatus(StrEnum):
    UNVALIDATED = "UNVALIDATED"
    VALID = "VALID"
    INVALID = "INVALID"


class MarketData(Contract):
    instrument_id: UUID
    symbol: str
    provider_id: str
    bid: Decimal | None = None
    ask: Decimal | None = None
    last_price: Decimal | None = None
    volume: Decimal | None = None
    event_timestamp: AwareDatetime
    received_timestamp: AwareDatetime
    data_quality: DataQuality = DataQuality.UNKNOWN
    source_metadata: dict[str, Any] = Field(default_factory=dict)

    _n1 = field_validator("event_timestamp", "received_timestamp")(_utc)

    @field_validator("ask")
    @classmethod
    def _ask_ge_bid(cls, v: Decimal | None, info) -> Decimal | None:  # type: ignore[no-untyped-def]
        bid = info.data.get("bid")
        if v is not None and bid is not None and v < bid:
            raise ValueError("ask must be >= bid")
        return v


class Instrument(Contract):
    id: UUID
    symbol: str
    name: str
    market: Market
    category: str
    quote_currency: str
    base_currency: str | None = None
    precision: int | None = None
    contract_size: Decimal | None = None
    minimum_volume: Decimal | None = None
    volume_step: Decimal | None = None
    tick_size: Decimal | None = None
    source_metadata: dict[str, Any] = Field(default_factory=dict)


class Strategy(Contract):
    id: UUID
    name: str
    version: int = Field(ge=1)
    source_type: str
    instrument: str
    timeframe: str
    entry_rules: list[dict[str, Any]] = Field(default_factory=list)
    exit_rules: list[dict[str, Any]] = Field(default_factory=list)
    stop_loss: dict[str, Any] | None = None
    take_profit: dict[str, Any] | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    validation_status: ValidationStatus = ValidationStatus.UNVALIDATED
    execution_mode: ExecutionMode = ExecutionMode.ANALYSIS_ONLY


class TradingSignal(Contract):
    id: UUID
    strategy_id: UUID
    instrument_id: UUID
    direction: Side
    entry_price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    timestamp: AwareDatetime
    expiration: AwareDatetime | None = None
    confidence: Decimal | None = Field(default=None, ge=0, le=1)
    reasons: list[str] = Field(default_factory=list)
    validation_status: ValidationStatus = ValidationStatus.UNVALIDATED


class OrderStatus(StrEnum):
    DRAFT = "DRAFT"
    PENDING = "PENDING"
    FILLED = "FILLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"
    UNKNOWN = "UNKNOWN"  # e.g. network loss after submit -> must reconcile with broker


class Order(Contract):
    id: UUID
    account_id: UUID
    instrument_id: UUID
    side: Side
    order_type: str
    volume: Decimal = Field(gt=0)
    requested_price: Decimal | None = None
    executed_price: Decimal | None = None
    stop_loss: Decimal | None = None
    take_profit: Decimal | None = None
    status: OrderStatus = OrderStatus.DRAFT
    provider_order_id: str | None = None
    idempotency_key: str = Field(min_length=8)


class RiskConfiguration(Contract):
    risk_per_trade: Decimal | None = None
    daily_loss_limit: Decimal | None = None
    weekly_loss_limit: Decimal | None = None
    monthly_loss_limit: Decimal | None = None
    maximum_drawdown: Decimal | None = None
    aggregate_risk_limit: Decimal | None = None
    maximum_positions: int | None = None
    maximum_leverage: Decimal | None = None
    enabled: bool = False

    def is_complete(self) -> bool:
        return all(
            getattr(self, f) is not None
            for f in (
                "risk_per_trade",
                "daily_loss_limit",
                "weekly_loss_limit",
                "monthly_loss_limit",
                "maximum_drawdown",
                "aggregate_risk_limit",
                "maximum_positions",
                "maximum_leverage",
            )
        )


class TradingLock(Contract):
    locked: bool
    reasons: list[str]


class ComponentHealth(Contract):
    name: str
    status: str  # up | down | not_configured | demo
    detail: str | None = None


class SystemHealth(Contract):
    phase: int
    version: str
    server_time_utc: AwareDatetime
    components: list[ComponentHealth]
    trading: TradingLock


ALL_CONTRACTS: dict[str, type[BaseModel]] = {
    "MarketData": MarketData,
    "Instrument": Instrument,
    "Strategy": Strategy,
    "TradingSignal": TradingSignal,
    "Order": Order,
    "RiskConfiguration": RiskConfiguration,
    "SystemHealth": SystemHealth,
}
