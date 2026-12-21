from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import JSON, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, IdMixin, TimestampMixin, utcnow


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(320), unique=True)
    display_name: Mapped[str] = mapped_column(String(120))
    locale: Mapped[str] = mapped_column(String(8), default="fa")
    is_active: Mapped[bool] = mapped_column(default=True)


class Instrument(IdMixin, TimestampMixin, Base):
    __tablename__ = "instruments"
    symbol: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    market: Mapped[str] = mapped_column(String(20))  # GLOBAL | IRAN
    category: Mapped[str] = mapped_column(String(30))  # SPOT_GOLD | GOLD_18K | MELTED_GOLD | COIN | FX
    quote_currency: Mapped[str] = mapped_column(String(10))
    base_currency: Mapped[str | None] = mapped_column(String(10))
    precision: Mapped[int | None]
    contract_size: Mapped[Decimal | None]
    minimum_volume: Mapped[Decimal | None]
    volume_step: Mapped[Decimal | None]
    tick_size: Mapped[Decimal | None]
    source_metadata: Mapped[dict | None] = mapped_column(JSON)


class MarketTick(IdMixin, Base):
    __tablename__ = "market_ticks"
    __table_args__ = (Index("ix_ticks_instr_time", "instrument_id", "event_timestamp"),)
    instrument_id: Mapped[UUID] = mapped_column(ForeignKey("instruments.id"))
    provider_id: Mapped[str] = mapped_column(String(60))
    bid: Mapped[Decimal | None]
    ask: Mapped[Decimal | None]
    last_price: Mapped[Decimal | None]
    volume: Mapped[Decimal | None]
    event_timestamp: Mapped[datetime]
    received_timestamp: Mapped[datetime] = mapped_column(default=utcnow)
    data_quality: Mapped[str] = mapped_column(String(20), default="UNKNOWN")
    source_metadata: Mapped[dict | None] = mapped_column(JSON)


class TradingAccount(IdMixin, TimestampMixin, Base):
    __tablename__ = "trading_accounts"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    alias: Mapped[str] = mapped_column(String(80))
    account_type: Mapped[str] = mapped_column(String(30))  # MT5_DEMO | MT5_LIVE | IRAN_PLATFORM | MANUAL
    broker: Mapped[str | None] = mapped_column(String(120))
    account_number_masked: Mapped[str | None] = mapped_column(String(40))
    currency: Mapped[str] = mapped_column(String(10))
    # Credentials are NEVER stored here; only an OS-keychain reference id.
    credential_ref: Mapped[str | None] = mapped_column(String(200))


class Strategy(IdMixin, TimestampMixin, Base):
    __tablename__ = "strategies"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    archived: Mapped[bool] = mapped_column(default=False)


class StrategyVersion(IdMixin, Base):
    __tablename__ = "strategy_versions"
    __table_args__ = (UniqueConstraint("strategy_id", "version"),)
    strategy_id: Mapped[UUID] = mapped_column(ForeignKey("strategies.id"))
    version: Mapped[int]
    source_type: Mapped[str] = mapped_column(String(20))  # VISUAL | PINE | MQL5 | DSL | NATURAL_LANGUAGE | AI
    source_code: Mapped[str | None] = mapped_column(Text)
    definition: Mapped[dict] = mapped_column(JSON)
    validation_status: Mapped[str] = mapped_column(String(20), default="UNVALIDATED")
    execution_mode: Mapped[str] = mapped_column(String(20), default="ANALYSIS_ONLY")
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class TradingSignal(IdMixin, Base):
    __tablename__ = "trading_signals"
    strategy_id: Mapped[UUID] = mapped_column(ForeignKey("strategies.id"))
    instrument_id: Mapped[UUID] = mapped_column(ForeignKey("instruments.id"))
    direction: Mapped[str] = mapped_column(String(5))
    entry_price: Mapped[Decimal | None]
    stop_loss: Mapped[Decimal | None]
    take_profit: Mapped[Decimal | None]
    timestamp: Mapped[datetime] = mapped_column(default=utcnow)
    expiration: Mapped[datetime | None]
    confidence: Mapped[Decimal | None]
    reasons: Mapped[list | None] = mapped_column(JSON)
    validation_status: Mapped[str] = mapped_column(String(20), default="UNVALIDATED")


class Order(IdMixin, TimestampMixin, Base):
    """Schema only. Phase 0 has no code path that creates or routes orders."""

    __tablename__ = "orders"
    account_id: Mapped[UUID] = mapped_column(ForeignKey("trading_accounts.id"))
    instrument_id: Mapped[UUID] = mapped_column(ForeignKey("instruments.id"))
    side: Mapped[str] = mapped_column(String(4))
    order_type: Mapped[str] = mapped_column(String(20))
    volume: Mapped[Decimal]
    requested_price: Mapped[Decimal | None]
    executed_price: Mapped[Decimal | None]
    stop_loss: Mapped[Decimal | None]
    take_profit: Mapped[Decimal | None]
    status: Mapped[str] = mapped_column(String(20))
    provider_order_id: Mapped[str | None] = mapped_column(String(80))
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)


class RiskConfiguration(IdMixin, TimestampMixin, Base):
    __tablename__ = "risk_configurations"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    account_id: Mapped[UUID | None] = mapped_column(ForeignKey("trading_accounts.id"))
    risk_per_trade: Mapped[Decimal | None]
    daily_loss_limit: Mapped[Decimal | None]
    weekly_loss_limit: Mapped[Decimal | None]
    monthly_loss_limit: Mapped[Decimal | None]
    maximum_drawdown: Mapped[Decimal | None]
    aggregate_risk_limit: Mapped[Decimal | None]
    maximum_positions: Mapped[int | None]
    maximum_leverage: Mapped[Decimal | None]
    enabled: Mapped[bool] = mapped_column(default=False)
    confirmed_by_owner_at: Mapped[datetime | None]


class AuditLog(IdMixin, Base):
    __tablename__ = "audit_logs"
    user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    occurred_at: Mapped[datetime] = mapped_column(default=utcnow)
    category: Mapped[str] = mapped_column(String(30))  # SECURITY | CONFIG | TRADING | SYSTEM
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str | None] = mapped_column(String(60))
    entity_id: Mapped[str | None] = mapped_column(String(60))
    before: Mapped[dict | None] = mapped_column(JSON)
    after: Mapped[dict | None] = mapped_column(JSON)


class BacktestRun(IdMixin, Base):
    """A completed backtest. Stores inputs and the summarized result; data_source says what it ran on."""

    __tablename__ = "backtest_runs"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    strategy_version_id: Mapped[UUID | None] = mapped_column(ForeignKey("strategy_versions.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    timeframe: Mapped[str] = mapped_column(String(5))
    data_source: Mapped[str] = mapped_column(String(20))  # DEMO | CSV
    bar_count: Mapped[int]
    config: Mapped[dict] = mapped_column(JSON)
    summary: Mapped[dict] = mapped_column(JSON)  # metrics, in/out-of-sample, monte carlo, warnings
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # Reproducibility (Increment 4): same engine + same data + same config must give the same result hash.
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("market_datasets.id"))
    data_class: Mapped[str | None] = mapped_column(String(10))
    engine_version: Mapped[str | None] = mapped_column(String(20))
    data_sha256: Mapped[str | None] = mapped_column(String(64))
    config_sha256: Mapped[str | None] = mapped_column(String(64))
    result_sha256: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (Index("ix_backtest_runs_user_created", "user_id", "created_at"),)


class ContractSpec(IdMixin, TimestampMixin, Base):
    """Broker-specific contract specification for one symbol, entered by the owner (no broker is assumed).

    `verification` is VERIFIED only when the owner confirms the values against the broker's own specification
    (e.g. MT5 → Symbol → Specification) and names that source. Anything else is UNVERIFIED.
    """

    __tablename__ = "contract_specs"
    __table_args__ = (UniqueConstraint("user_id", "symbol", name="uq_contract_specs_user_symbol"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    account_currency: Mapped[str | None] = mapped_column(String(10))
    contract_size: Mapped[Decimal | None]
    tick_size: Mapped[Decimal | None]
    tick_value: Mapped[Decimal | None]  # value of one tick for 1.0 lot, in account currency
    min_volume: Mapped[Decimal | None]
    volume_step: Mapped[Decimal | None]
    max_volume: Mapped[Decimal | None]
    leverage: Mapped[Decimal | None]  # e.g. 100 for 1:100
    margin_rate: Mapped[Decimal | None]  # optional; fraction of notional (overrides leverage when set)
    spread: Mapped[Decimal | None]  # typical spread in price units
    commission_per_lot_side: Mapped[Decimal | None]
    verification: Mapped[str] = mapped_column(String(12), default="UNVERIFIED")  # VERIFIED | UNVERIFIED
    source: Mapped[str | None] = mapped_column(Text)
    verified_at: Mapped[datetime | None]


class MarketDataset(IdMixin, Base):
    """An immutable set of OHLC candles. `data_class` separates synthetic, fixture and owner-declared real data."""

    __tablename__ = "market_datasets"
    __table_args__ = (UniqueConstraint("user_id", "symbol", "timeframe", "data_sha256", name="uq_market_datasets_user_content"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    timeframe: Mapped[str] = mapped_column(String(5))
    data_class: Mapped[str] = mapped_column(String(10))  # DEMO | FIXTURE | REAL (REAL = declared by the owner)
    source_label: Mapped[str] = mapped_column(Text)
    original_filename: Mapped[str | None] = mapped_column(String(255))
    file_sha256: Mapped[str | None] = mapped_column(String(64))  # raw upload bytes
    data_sha256: Mapped[str] = mapped_column(String(64))  # canonical candles - what backtests hash
    bar_count: Mapped[int]
    first_bar: Mapped[datetime]
    last_bar: Mapped[datetime]
    timezone: Mapped[str] = mapped_column(String(40), default="UTC")
    validation: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class MarketCandle(Base):
    __tablename__ = "market_candles"
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("market_datasets.id", ondelete="CASCADE"), primary_key=True)
    t: Mapped[datetime] = mapped_column(primary_key=True)
    o: Mapped[Decimal]
    h: Mapped[Decimal]
    l: Mapped[Decimal]  # noqa: E741
    c: Mapped[Decimal]
