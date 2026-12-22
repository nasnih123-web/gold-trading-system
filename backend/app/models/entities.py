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
    # Local multi-user auth (web panel mode). Argon2id hash (legacy PBKDF2-SHA256 hashes are re-hashed at the next
    # successful login); NULL for the desktop owner (per-launch token).
    password_hash: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="owner")  # owner | admin | viewer
    # Increment 9: password change time; TOTP MFA (secret encrypted with GTS_DATA_ENCRYPTION_KEY; last accepted
    # 30-second step stored to refuse replays).
    password_changed_at: Mapped[datetime | None]
    totp_secret_enc: Mapped[str | None] = mapped_column(Text)
    totp_enabled: Mapped[bool] = mapped_column(default=False, server_default="0")
    totp_last_step: Mapped[int | None]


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
    archived: Mapped[bool] = mapped_column(default=False)
    # Bumped by an UPDATE at the start of every order / fill transaction: the row lock (PostgreSQL) or RESERVED lock
    # (SQLite) serialises risk checks per account, so max-positions / idempotency checks cannot race.
    lock_version: Mapped[int] = mapped_column(default=0, server_default="0")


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
    # Increment 5: traceability of compiled / converted versions (NULL for versions saved before 0009).
    compiler_version: Mapped[str | None] = mapped_column(String(40))  # e.g. graph-compiler/1.0.0, pine-converter/1.1.0
    source_sha256: Mapped[str | None] = mapped_column(String(64))  # canonical hash of the source the version came from
    origin: Mapped[dict | None] = mapped_column(JSON)  # e.g. AI provider/model, removed fields, review_required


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
    strategy_version_id: Mapped[UUID | None] = mapped_column(ForeignKey("strategy_versions.id"))
    timeframe: Mapped[str | None] = mapped_column(String(5))
    bar_time: Mapped[datetime | None]  # close time of the last CLOSED bar the signal was computed on
    data_class: Mapped[str | None] = mapped_column(String(10))  # DEMO | FIXTURE | REAL | MANUAL


class Order(IdMixin, TimestampMixin, Base):
    """An order. In this build only mode=PAPER orders are ever filled (simulated); LIVE has no adapter."""

    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("user_id", "idempotency_key", name="uq_orders_user_idempotency_key"),)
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
    # Increment 9 (KNOWN_ISSUES #43): the idempotency key is unique per user (tenant), not globally.
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    idempotency_key: Mapped[str] = mapped_column(String(80))
    mode: Mapped[str] = mapped_column(String(10), default="PAPER")  # PAPER | LIVE
    symbol: Mapped[str | None] = mapped_column(String(40))
    request_sha256: Mapped[str | None] = mapped_column(String(64))  # same key + different request -> rejected
    reason: Mapped[str | None] = mapped_column(Text)  # rejection / cancel reason
    strategy_id: Mapped[UUID | None] = mapped_column(ForeignKey("strategies.id"))
    position_id: Mapped[UUID | None] = mapped_column(ForeignKey("positions.id"))
    filled_at: Mapped[datetime | None]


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
    consecutive_loss_limit: Mapped[int | None]
    # Increment 1: equity drawdown per period (overall = maximum_drawdown from the high-water mark), cost buffers and
    # data-freshness policy. None = not set by the owner (no value is assumed).
    daily_drawdown_limit: Mapped[Decimal | None]
    weekly_drawdown_limit: Mapped[Decimal | None]
    require_stop_loss: Mapped[bool] = mapped_column(default=False, server_default="0")
    slippage_buffer_ticks: Mapped[Decimal | None]
    expected_holding_nights: Mapped[int | None]
    quote_max_age_seconds: Mapped[int | None]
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
    """Broker-specific contract specification for one symbol and one profile (broker/account), entered by the owner.

    verification:
    * UNVERIFIED         - anything not confirmed;
    * USER_VERIFIED      - the owner confirmed the values against the broker's own specification and named the source
                           (a self-attestation; nothing cross-checked it);
    * PROVIDER_VERIFIED  - every sizing field matched a configured broker/data connector's own symbol specification
                           (set only by code that read the connector, never by an API request).
    Iranian instruments use `unit` (GRAM | MESGHAL | COIN) with `grams_per_unit` / `purity` when known.
    """

    __tablename__ = "contract_specs"
    __table_args__ = (UniqueConstraint("user_id", "symbol", "profile", name="uq_contract_specs_user_symbol_profile"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    profile: Mapped[str] = mapped_column(String(60), default="default")  # e.g. "Broker X - cent account"
    account_id: Mapped[UUID | None] = mapped_column(ForeignKey("trading_accounts.id"))
    unit: Mapped[str] = mapped_column(String(10), default="LOT")  # LOT | GRAM | MESGHAL | COIN | OUNCE
    grams_per_unit: Mapped[Decimal | None]
    purity: Mapped[Decimal | None]  # fineness, e.g. 0.750 for 18K; informative
    tick_value_currency: Mapped[str | None] = mapped_column(String(10))  # currency tick_value is quoted in
    provider_source: Mapped[str | None] = mapped_column(Text)
    provider_verified_at: Mapped[datetime | None]
    account_currency: Mapped[str | None] = mapped_column(String(10))
    contract_size: Mapped[Decimal | None]
    tick_size: Mapped[Decimal | None]
    tick_value: Mapped[Decimal | None]  # value of one tick for 1.0 lot, in tick_value_currency (default: account currency)
    min_volume: Mapped[Decimal | None]
    volume_step: Mapped[Decimal | None]
    max_volume: Mapped[Decimal | None]
    leverage: Mapped[Decimal | None]  # e.g. 100 for 1:100
    margin_rate: Mapped[Decimal | None]  # optional; fraction of notional (overrides leverage when set)
    spread: Mapped[Decimal | None]  # typical spread in price units
    commission_per_lot_side: Mapped[Decimal | None]
    # Overnight financing per 1.0 volume per night, in tick_value_currency (default: account currency); negative = cost.
    swap_long: Mapped[Decimal | None]
    swap_short: Mapped[Decimal | None]
    verification: Mapped[str] = mapped_column(String(20), default="UNVERIFIED")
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
    timezone: Mapped[str] = mapped_column(String(40), default="UTC")  # time zone the source file was in (stored as UTC)
    validation: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    # USER_DECLARED for REAL data the owner declared; PROVIDER_VERIFIED only when a configured connector
    # supplied/cross-checked it; NOT_APPLICABLE for DEMO and FIXTURE.
    verification: Mapped[str] = mapped_column(String(20), default="NOT_APPLICABLE")


class MarketCandle(Base):
    __tablename__ = "market_candles"
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("market_datasets.id", ondelete="CASCADE"), primary_key=True)
    t: Mapped[datetime] = mapped_column(primary_key=True)
    o: Mapped[Decimal]
    h: Mapped[Decimal]
    l: Mapped[Decimal]  # noqa: E741
    c: Mapped[Decimal]


class FxRate(IdMixin, Base):
    """An explicit conversion rate entered by the owner (or a connector). 1 base = rate quote."""

    __tablename__ = "fx_rates"
    __table_args__ = (UniqueConstraint("user_id", "base", "quote", name="uq_fx_rates_user_pair"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    base: Mapped[str] = mapped_column(String(10))
    quote: Mapped[str] = mapped_column(String(10))
    rate: Mapped[Decimal]
    source: Mapped[str] = mapped_column(Text)
    origin: Mapped[str] = mapped_column(String(20), default="USER_ENTERED")  # USER_ENTERED | PROVIDER
    as_of: Mapped[datetime]
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class UserSession(IdMixin, Base):
    __tablename__ = "user_sessions"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    token_sha256: Mapped[str] = mapped_column(String(64), unique=True)  # only the hash is stored
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    expires_at: Mapped[datetime]  # absolute expiry
    revoked_at: Mapped[datetime | None]
    # Increment 9: idle expiry, device list, rotation and revocation reason.
    last_seen_at: Mapped[datetime | None]
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(200))
    revoke_reason: Mapped[str | None] = mapped_column(String(40))
    mfa: Mapped[bool] = mapped_column(default=False, server_default="0")  # session established with a TOTP code


class AppSetting(Base):
    """Per-user settings (non-secret). Secrets live in the OS keychain, never here."""

    __tablename__ = "app_settings"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class Notification(IdMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_created", "user_id", "created_at"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    category: Mapped[str] = mapped_column(String(30))  # SIGNAL | POSITION | RISK | SYSTEM | API | EMERGENCY
    severity: Mapped[str] = mapped_column(String(10), default="info")  # info | warning | critical
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(Text)
    data: Mapped[dict | None] = mapped_column(JSON)
    read_at: Mapped[datetime | None]
    delivered_telegram: Mapped[bool] = mapped_column(default=False)


class AiRequest(IdMixin, Base):
    __tablename__ = "ai_requests"
    __table_args__ = (Index("ix_ai_requests_user_created", "user_id", "created_at"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20))  # OK | ERROR | CIRCUIT_OPEN | NOT_CONFIGURED
    prompt_tokens: Mapped[int | None]
    completion_tokens: Mapped[int | None]
    latency_ms: Mapped[int | None]
    cost_usd: Mapped[Decimal | None]
    error: Mapped[str | None] = mapped_column(Text)


class Position(IdMixin, Base):
    """A position on an account. Only PAPER positions are ever opened by this build."""

    __tablename__ = "positions"
    __table_args__ = (Index("ix_positions_account_status", "account_id", "status"),)
    account_id: Mapped[UUID] = mapped_column(ForeignKey("trading_accounts.id"))
    mode: Mapped[str] = mapped_column(String(10), default="PAPER")
    symbol: Mapped[str] = mapped_column(String(40))
    side: Mapped[str] = mapped_column(String(4))  # BUY | SELL
    volume: Mapped[Decimal]
    entry_price: Mapped[Decimal]
    stop_loss: Mapped[Decimal | None]
    take_profit: Mapped[Decimal | None]
    opened_at: Mapped[datetime] = mapped_column(default=utcnow)
    closed_at: Mapped[datetime | None]
    close_price: Mapped[Decimal | None]
    realized_pnl: Mapped[Decimal | None]
    commission: Mapped[Decimal] = mapped_column(default=Decimal(0))
    status: Mapped[str] = mapped_column(String(10), default="OPEN")  # OPEN | CLOSED
    close_reason: Mapped[str | None] = mapped_column(String(30))
    strategy_id: Mapped[UUID | None] = mapped_column(ForeignKey("strategies.id"))
    note: Mapped[str | None] = mapped_column(Text)


class LedgerEntry(IdMixin, Base):
    """Cash movements of an account. The software never moves money: entries are records, not transfers."""

    __tablename__ = "ledger_entries"
    __table_args__ = (Index("ix_ledger_account_time", "account_id", "occurred_at"),)
    account_id: Mapped[UUID] = mapped_column(ForeignKey("trading_accounts.id"))
    occurred_at: Mapped[datetime] = mapped_column(default=utcnow)
    entry_type: Mapped[str] = mapped_column(String(20))  # DEPOSIT | WITHDRAWAL | ADJUSTMENT | TRADE_PNL | COMMISSION
    amount: Mapped[Decimal]  # signed, in `currency`
    currency: Mapped[str] = mapped_column(String(10))
    data_source: Mapped[str] = mapped_column(String(20))  # MANUAL | PAPER | SYNCHRONIZED
    verification: Mapped[str] = mapped_column(String(20))  # MANUALLY_ENTERED | UNVERIFIED | CONFIRMED | SYNCHRONIZED
    reference: Mapped[str | None] = mapped_column(String(120))
    payment_method: Mapped[str | None] = mapped_column(String(60))
    provider: Mapped[str | None] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(Text)
    position_id: Mapped[UUID | None] = mapped_column(ForeignKey("positions.id"))


class WalkForwardRun(IdMixin, Base):
    """A stored walk-forward analysis (KNOWN_ISSUES #31) so it can be re-verified from storage."""

    __tablename__ = "walkforward_runs"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    strategy_version_id: Mapped[UUID | None] = mapped_column(ForeignKey("strategy_versions.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    timeframe: Mapped[str] = mapped_column(String(5))
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("market_datasets.id"))
    data_class: Mapped[str] = mapped_column(String(10))
    engine_version: Mapped[str] = mapped_column(String(20))
    data_sha256: Mapped[str] = mapped_column(String(64))
    config_sha256: Mapped[str] = mapped_column(String(64))
    result_sha256: Mapped[str] = mapped_column(String(64))
    config: Mapped[dict] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON)


class AccountRiskState(Base):
    """Persisted drawdown state of one account (survives restarts; never reset implicitly).

    high_water_mark only rises with equity, and moves with deposits/withdrawals (cash-flow adjusted). Day / week start
    equity is the first VALID equity observed in a new UTC day / ISO week (UTC). A breach sets halted=True until the
    owner resumes through POST /trading/risk/resume (audited).
    """

    __tablename__ = "account_risk_states"
    account_id: Mapped[UUID] = mapped_column(ForeignKey("trading_accounts.id"), primary_key=True)
    currency: Mapped[str] = mapped_column(String(10))
    high_water_mark: Mapped[Decimal]
    hwm_at: Mapped[datetime]
    day_key: Mapped[str] = mapped_column(String(10))
    day_start_equity: Mapped[Decimal]
    week_key: Mapped[str] = mapped_column(String(10))
    week_start_equity: Mapped[Decimal]
    last_equity: Mapped[Decimal]
    last_equity_at: Mapped[datetime]
    halted: Mapped[bool] = mapped_column(default=False)
    halt_policy: Mapped[str | None] = mapped_column(String(20))  # DAILY | WEEKLY | OVERALL
    halt_reason: Mapped[str | None] = mapped_column(Text)
    halt_drawdown_pct: Mapped[Decimal | None]
    halt_equity: Mapped[Decimal | None]
    halted_at: Mapped[datetime | None]
    resumed_at: Mapped[datetime | None]
    resume_note: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class ProviderTick(IdMixin, Base):
    """One quote received from a market-data provider (or entered manually), stored as received.

    `source_timestamp` is the provider's own time (NULL if the source gives none); `received_timestamp` is when GTS
    got it. Both UTC. `provenance` is one of the eight mission labels; `quality` is the 0-100 score at receive time.
    The unique key makes re-polling idempotent: the same provider price at the same source time is stored once.
    """

    __tablename__ = "provider_ticks"
    __table_args__ = (
        UniqueConstraint("user_id", "provider_id", "symbol", "source_timestamp", name="uq_provider_ticks_source"),
        Index("ix_provider_ticks_symbol_time", "user_id", "symbol", "received_timestamp"),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    provider_id: Mapped[str] = mapped_column(String(40))
    provider_symbol: Mapped[str] = mapped_column(String(40))
    bid: Mapped[Decimal | None]
    ask: Mapped[Decimal | None]
    last: Mapped[Decimal | None]
    volume: Mapped[Decimal | None]
    source_timestamp: Mapped[datetime | None]
    received_timestamp: Mapped[datetime] = mapped_column(default=utcnow)
    provenance: Mapped[str] = mapped_column(String(20))
    delivery: Mapped[str] = mapped_column(String(10), default="UNKNOWN")
    quality: Mapped[int]
    unit: Mapped[str | None] = mapped_column(String(80))
    meta: Mapped[dict | None] = mapped_column(JSON)


class MarketProviderState(Base):
    """Persisted health of one provider for one user (survives restarts and is shared by workers)."""

    __tablename__ = "market_provider_states"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    provider_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    health: Mapped[dict] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class DatasetUpload(IdMixin, Base):
    """A chunked CSV upload in progress (KNOWN_ISSUES #29). Chunks are stored until `complete` streams them into
    one immutable dataset; then the chunks are deleted and dataset_id is set."""

    __tablename__ = "dataset_uploads"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    timeframe: Mapped[str] = mapped_column(String(5))
    data_class: Mapped[str] = mapped_column(String(10))
    source_label: Mapped[str] = mapped_column(Text)
    original_filename: Mapped[str | None] = mapped_column(String(255))
    source_timezone: Mapped[str] = mapped_column(String(40), default="UTC")
    status: Mapped[str] = mapped_column(String(12), default="OPEN")  # OPEN | COMPLETE | FAILED
    chunks: Mapped[int] = mapped_column(default=0)
    bytes: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None] = mapped_column(Text)
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("market_datasets.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    completed_at: Mapped[datetime | None]


class DatasetUploadChunk(Base):
    __tablename__ = "dataset_upload_chunks"
    upload_id: Mapped[UUID] = mapped_column(ForeignKey("dataset_uploads.id", ondelete="CASCADE"), primary_key=True)
    seq: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))


class NewsItemRow(IdMixin, Base):
    """A normalized headline. Only title, short summary and link are stored (no full article text)."""

    __tablename__ = "news_items"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key", name="uq_news_items_dedupe"),
        Index("ix_news_items_published", "user_id", "published_at"),
        Index("ix_news_items_title_key", "user_id", "title_key"),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    source_id: Mapped[str] = mapped_column(String(40))
    source_name: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(8))
    published_at: Mapped[datetime | None]
    ingested_at: Mapped[datetime] = mapped_column(default=utcnow)
    dedupe_key: Mapped[str] = mapped_column(String(64))
    title_key: Mapped[str] = mapped_column(String(64))
    duplicate_of: Mapped[UUID | None] = mapped_column(ForeignKey("news_items.id", ondelete="SET NULL"))
    categories: Mapped[list] = mapped_column(JSON)
    trust: Mapped[str] = mapped_column(String(20))
    provenance: Mapped[str] = mapped_column(String(20))
    attribution: Mapped[str | None] = mapped_column(Text)
    injection_signals: Mapped[list | None] = mapped_column(JSON)


class EconomicEvent(IdMixin, Base):
    """One scheduled release / decision. Values are strings exactly as the source gives them (units differ).

    `actual_published_at` is when GTS first saw the actual value - a backtest or chart "as of" an earlier time never
    sees it (look-ahead safety). `revisions` keeps every change of actual / forecast / previous with its time."""

    __tablename__ = "economic_events"
    __table_args__ = (
        UniqueConstraint("user_id", "source_id", "external_id", name="uq_economic_events_source"),
        Index("ix_economic_events_time", "user_id", "scheduled_at"),
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    source_id: Mapped[str] = mapped_column(String(40))
    external_id: Mapped[str] = mapped_column(String(200))
    title: Mapped[str] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(String(8))
    currency: Mapped[str | None] = mapped_column(String(8))
    categories: Mapped[list] = mapped_column(JSON)
    impact: Mapped[str] = mapped_column(String(8))
    impact_source: Mapped[str] = mapped_column(String(20))
    scheduled_at: Mapped[datetime]
    time_precision: Mapped[str] = mapped_column(String(10))
    tentative: Mapped[bool] = mapped_column(default=False)
    actual: Mapped[str | None] = mapped_column(String(60))
    forecast: Mapped[str | None] = mapped_column(String(60))
    previous: Mapped[str | None] = mapped_column(String(60))
    revised_previous: Mapped[str | None] = mapped_column(String(60))
    unit: Mapped[str | None] = mapped_column(String(30))
    actual_published_at: Mapped[datetime | None]
    revisions: Mapped[list | None] = mapped_column(JSON)
    provenance: Mapped[str] = mapped_column(String(20))
    source_url: Mapped[str | None] = mapped_column(Text)
    attribution: Mapped[str | None] = mapped_column(Text)
    ingested_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
    alerted_at: Mapped[datetime | None]


class ChartDrawing(IdMixin, Base):
    """A user drawing on a chart, bound to symbol + timeframe and owned by a user (optionally one trading account).

    points: list of {"t": ISO-8601 UTC | null, "p": price | null} anchors; which coordinates are required depends on
    kind (see app/api/routes/chart.py). style: {"color": "#rrggbb", "width": 1..8, "dash": "solid|dashed|dotted"}.
    """

    __tablename__ = "chart_drawings"
    __table_args__ = (Index("ix_chart_drawings_scope", "user_id", "symbol", "timeframe"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    account_id: Mapped[UUID | None] = mapped_column(ForeignKey("trading_accounts.id"))
    symbol: Mapped[str] = mapped_column(String(40))
    timeframe: Mapped[str] = mapped_column(String(5))
    kind: Mapped[str] = mapped_column(String(24))
    points: Mapped[list] = mapped_column(JSON)
    style: Mapped[dict] = mapped_column(JSON)
    text: Mapped[str | None] = mapped_column(String(500))
    visible: Mapped[bool] = mapped_column(default=True)
    revision: Mapped[int] = mapped_column(default=1)  # optimistic concurrency: PUT must send the current revision
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class StrategyGraph(IdMixin, Base):
    """One immutable saved version of a Strategy Builder flow-canvas graph. graph_key groups the versions of one
    graph; every save is a new version (never overwritten). A version that compiled and was published links the
    StrategyVersion it produced."""

    __tablename__ = "strategy_graphs"
    __table_args__ = (UniqueConstraint("graph_key", "version", name="uq_strategy_graphs_key_version"),
                      Index("ix_strategy_graphs_user", "user_id", "graph_key"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    graph_key: Mapped[UUID]
    version: Mapped[int]
    name: Mapped[str] = mapped_column(String(120))
    graph: Mapped[dict] = mapped_column(JSON)
    graph_sha256: Mapped[str] = mapped_column(String(64))
    compiler_version: Mapped[str] = mapped_column(String(40))
    compile_status: Mapped[str] = mapped_column(String(10))  # OK | ERROR
    compile_errors: Mapped[list] = mapped_column(JSON)
    strategy_version_id: Mapped[UUID | None] = mapped_column(ForeignKey("strategy_versions.id"))
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class ForwardRun(IdMixin, Base):
    """Increment 6: one forward test of one strategy version on one symbol / timeframe / data source.

    Everything that defines the run (strategy version + definition hash, symbol, timeframe, data source, cost model,
    engine version, config hash) is written once at creation and never updated. `cursor_bar_time` is the open time of
    the last bar the run has processed: a restart resumes after it, so no bar is evaluated twice. mode LIVE evaluates
    newly closed bars built from provider ticks; mode REPLAY walks a stored dataset and is labelled REPLAY everywhere.
    """

    __tablename__ = "forward_runs"
    __table_args__ = (Index("ix_forward_runs_user", "user_id", "created_at"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(120))
    mode: Mapped[str] = mapped_column(String(10))  # LIVE | REPLAY
    status: Mapped[str] = mapped_column(String(12), default="CREATED")  # CREATED | RUNNING | STOPPED | COMPLETED | ERROR
    strategy_id: Mapped[UUID] = mapped_column(ForeignKey("strategies.id"))
    strategy_version_id: Mapped[UUID] = mapped_column(ForeignKey("strategy_versions.id"))
    strategy_version: Mapped[int]
    strategy_definition_sha256: Mapped[str] = mapped_column(String(64))
    symbol: Mapped[str] = mapped_column(String(40))
    timeframe: Mapped[str] = mapped_column(String(5))
    provider_id: Mapped[str | None] = mapped_column(String(40))  # LIVE: provider whose ticks build the bars
    dataset_id: Mapped[UUID | None] = mapped_column(ForeignKey("market_datasets.id"))  # REPLAY
    data_source: Mapped[str] = mapped_column(String(200))  # human-readable, e.g. "provider twelvedata" / "dataset <id>"
    data_class: Mapped[str] = mapped_column(String(20))  # provenance label of the bars (REAL, FIXTURE, DEMO, ...)
    account_id: Mapped[UUID] = mapped_column(ForeignKey("trading_accounts.id"))  # PAPER account positions go to
    config: Mapped[dict] = mapped_column(JSON)
    config_sha256: Mapped[str] = mapped_column(String(64))
    engine_version: Mapped[str] = mapped_column(String(60))
    initial_equity: Mapped[Decimal]
    cursor_bar_time: Mapped[datetime | None]
    state: Mapped[dict] = mapped_column(JSON, default=dict)  # pending action, bars in position; written with the cursor
    seq: Mapped[int] = mapped_column(default=0)  # number of decisions recorded (next decision gets seq + 1)
    chain_sha256: Mapped[str] = mapped_column(String(64))  # hash of the latest decision record (genesis = config hash)
    lock_version: Mapped[int] = mapped_column(default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    started_at: Mapped[datetime | None]
    stopped_at: Mapped[datetime | None]
    last_step_at: Mapped[datetime | None]


class ForwardDecision(IdMixin, Base):
    """What the strategy decided on one CLOSED bar, recorded when it was decided. One row per (run, bar); the record
    hash chains every decision to the previous one, so an edited or deleted row is detectable."""

    __tablename__ = "forward_decisions"
    __table_args__ = (UniqueConstraint("run_id", "bar_time", name="uq_forward_decisions_run_bar"),
                      UniqueConstraint("run_id", "seq", name="uq_forward_decisions_run_seq"))
    run_id: Mapped[UUID] = mapped_column(ForeignKey("forward_runs.id", ondelete="CASCADE"))
    seq: Mapped[int]
    bar_time: Mapped[datetime]  # open time of the closed bar
    bar_close_time: Mapped[datetime]  # = data timestamp: the moment the bar's data was complete
    bar: Mapped[dict] = mapped_column(JSON)  # o h l c ticks
    data_source: Mapped[str] = mapped_column(String(200))
    data_class: Mapped[str] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(20))  # ENTER_LONG ENTER_SHORT EXIT HOLD NONE WARMUP SKIPPED_LATE SKIPPED_INVALID
    reasons: Mapped[list] = mapped_column(JSON)
    reference_price: Mapped[Decimal | None]
    stop_loss: Mapped[Decimal | None]
    take_profit: Mapped[Decimal | None]
    decided_at: Mapped[datetime]  # wall clock (LIVE) or replay clock (REPLAY = bar close time)
    outcome: Mapped[str] = mapped_column(String(20), default="RECORDED")  # RECORDED PENDING EXECUTED REJECTED NOT_EXECUTED
    outcome_detail: Mapped[str | None] = mapped_column(Text)
    executed_at: Mapped[datetime | None]
    order_id: Mapped[UUID | None] = mapped_column(ForeignKey("orders.id"))
    prev_sha256: Mapped[str] = mapped_column(String(64))
    record_sha256: Mapped[str] = mapped_column(String(64))


class ForwardTrade(IdMixin, Base):
    """One paper trade opened by a forward run (through the normal paper order path and risk engine) and its result."""

    __tablename__ = "forward_trades"
    __table_args__ = (UniqueConstraint("entry_decision_id", name="uq_forward_trades_entry_decision"),
                      Index("ix_forward_trades_run", "run_id", "entry_time"))
    run_id: Mapped[UUID] = mapped_column(ForeignKey("forward_runs.id", ondelete="CASCADE"))
    entry_decision_id: Mapped[UUID] = mapped_column(ForeignKey("forward_decisions.id"))
    exit_decision_id: Mapped[UUID | None] = mapped_column(ForeignKey("forward_decisions.id"))
    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"))
    position_id: Mapped[UUID] = mapped_column(ForeignKey("positions.id"))
    side: Mapped[str] = mapped_column(String(4))
    volume: Mapped[Decimal]
    status: Mapped[str] = mapped_column(String(10), default="OPEN")  # OPEN | CLOSED
    entry_time: Mapped[datetime]  # execution timestamp (wall clock LIVE / replay clock REPLAY)
    entry_price: Mapped[Decimal]
    entry_reference: Mapped[Decimal]  # close of the signal bar
    entry_spread: Mapped[Decimal]
    entry_slippage: Mapped[Decimal]  # adverse distance between the fill and the quoted side price
    stop_loss: Mapped[Decimal | None]
    take_profit: Mapped[Decimal | None]
    exit_time: Mapped[datetime | None]
    exit_price: Mapped[Decimal | None]
    exit_spread: Mapped[Decimal | None]
    exit_slippage: Mapped[Decimal | None]
    exit_reason: Mapped[str | None] = mapped_column(String(20))
    gross_pnl: Mapped[Decimal | None]
    commission: Mapped[Decimal | None]
    swap: Mapped[Decimal | None]
    spread_cost: Mapped[Decimal | None]
    net_pnl: Mapped[Decimal | None]
    equity_before: Mapped[Decimal]
    bars_held: Mapped[int] = mapped_column(default=0)
    record_sha256: Mapped[str | None] = mapped_column(String(64))


class BrokerOrder(IdMixin, Base):
    """Increment 8: an order routed through a BrokerAdapter (only the in-memory SIMULATOR exists in this build).

    Persisted BEFORE the adapter is called (state NEW, then SUBMITTING), so a crash or disconnect can always be
    recovered by querying the broker for `client_order_id` - never by sending again. `history` keeps every state
    transition with its time and cause.
    """

    __tablename__ = "broker_orders"
    __table_args__ = (UniqueConstraint("user_id", "client_order_id", name="uq_broker_orders_user_client_id"),
                      Index("ix_broker_orders_user_state", "user_id", "state"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    adapter: Mapped[str] = mapped_column(String(40))
    account_ref: Mapped[str] = mapped_column(String(80))
    client_order_id: Mapped[str] = mapped_column(String(80))
    broker_order_id: Mapped[str | None] = mapped_column(String(80))
    symbol: Mapped[str] = mapped_column(String(40))
    side: Mapped[str] = mapped_column(String(4))
    order_type: Mapped[str] = mapped_column(String(20))
    volume: Mapped[Decimal]
    price: Mapped[Decimal | None]
    stop_loss: Mapped[Decimal | None]
    take_profit: Mapped[Decimal | None]
    request_sha256: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(20))
    filled_volume: Mapped[Decimal] = mapped_column(default=Decimal(0))
    avg_fill_price: Mapped[Decimal | None]
    last_error: Mapped[str | None] = mapped_column(Text)
    history: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class LiveApproval(IdMixin, Base):
    """Increment 8: the owner's explicit, audited, revocable approval for live trading on one broker account.

    An approval is necessary but never sufficient: the Live Safety Gate checks every other condition too, and in this
    build the gate stays closed with LIVE_ADAPTER_NOT_INCLUDED. status: PENDING | APPROVED | REVOKED.
    """

    __tablename__ = "live_approvals"
    __table_args__ = (Index("ix_live_approvals_user_status", "user_id", "status"),)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    broker: Mapped[str] = mapped_column(String(80))
    account_ref: Mapped[str] = mapped_column(String(80))
    symbols: Mapped[list] = mapped_column(JSON, default=list)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="PENDING")
    requested_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    requested_at: Mapped[datetime] = mapped_column(default=utcnow)
    approved_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None]
    expires_at: Mapped[datetime | None]
    risk_confirmed_at: Mapped[datetime | None]  # the risk confirmation the approval was given against
    revoked_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    revoked_at: Mapped[datetime | None]
    revoke_reason: Mapped[str | None] = mapped_column(Text)


class AuthRateLimit(Base):
    """Increment 9: login rate-limit counters shared by every worker (GTS_RATE_LIMIT_BACKEND=database).

    One row per key ("acct:<email sha>" or "ip:<address>") and fixed window. Expired rows are pruned on use."""

    __tablename__ = "auth_rate_limits"
    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    window_start: Mapped[datetime]
    count: Mapped[int] = mapped_column(default=0)


class UserSecret(Base):
    """Increment 9: per-user secrets for CLOUD deployments (GTS_SECRET_BACKEND=database), where no OS keychain exists.

    Values are Fernet-encrypted with GTS_DATA_ENCRYPTION_KEY before they reach the database; the API never returns
    them. The desktop app keeps using the OS keychain."""

    __tablename__ = "user_secrets"
    user_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(60), primary_key=True)
    value_enc: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
