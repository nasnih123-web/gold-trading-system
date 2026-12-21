# Database Design

PostgreSQL. Migration `backend/alembic/versions/0001_initial_schema.py` (verified: upgrade/downgrade/upgrade on PostgreSQL 17.12).

Conventions: UUID PKs; `NUMERIC(28,10)` for every price/amount (`Decimal` in Python); `TIMESTAMP WITH TIME ZONE` stored in UTC; constraint naming convention for stable migrations; every user-owned row carries `user_id` (multi-user from day one).

| Table | Purpose | Notes |
|---|---|---|
| users | accounts of the app | email unique, locale |
| instruments | symbol registry | contract_size/tick_size nullable — never guessed |
| market_ticks | tick history | index (instrument_id, event_timestamp); event vs received timestamps; data_quality |
| trading_accounts | broker/manual accounts | `credential_ref` only (OS keychain id); no secrets |
| strategies / strategy_versions | lifecycle + immutable versions | unique (strategy_id, version); source_code stored as text, never executed |
| trading_signals | strategy output | confidence 0..1, reasons JSON |
| orders | future execution records | `idempotency_key` unique; status UNKNOWN for reconciliation |
| risk_configurations | per user/account | all limits nullable; `enabled=false`; `confirmed_by_owner_at` required before any trading |
| audit_logs | change history | before/after JSON, category, actor |

Phase 1 note: the initial migration uses `create_all`; all later migrations must be explicit autogenerate+review. Consider TimescaleDB for `market_ticks` if tick volume grows.

| backtest_runs (0002) | stored backtests: inputs, data_source DEMO/CSV, summary | explicit migration; index (user_id, created_at) |
| contract_specs (0003) | owner-entered broker contract spec per symbol, VERIFIED/UNVERIFIED | unique (user_id, symbol) |
| market_datasets, market_candles (0004) | immutable candle datasets, class DEMO/FIXTURE/REAL, content hash; candles PK (dataset_id, t) | backtest_runs gains dataset_id, data_class, engine_version, data/config/result sha256 |
