# Data Flow

## Phase 0 (implemented)
1. Tauri shell generates token → starts backend with `GTS_LOCAL_API_TOKEN` → UI obtains `{base_url, token}` via IPC command `backend_config`.
2. UI polls `GET /api/v1/health/system` every 10 s (shared `BackendProvider`). Any failure → status "down" (fail closed).
3. UI pages render DEMO data from `src/mocks/data.ts`; backend exposes the same instrument set via `/market/*` tagged `data_quality=DEMO`.
4. `POST /trading/orders` and `/trading/emergency/*` always return **423 Locked**.

## Target flow (Phase 1+)
```
Provider → MarketDataProvider → validate (bid≤ask, UTC, staleness) → tick store
   → StrategyEngine → TradingSignal → RiskEngine.check() ──deny──► audit + notify
                                            │allow
                                            ▼
                                   Execution (idempotency_key) → BrokerAdapter
                                            │ ack / timeout
                                            ▼
                           Reconciliation with broker state (UNKNOWN → freeze)
```
AI requests sit off the hot path: they enrich analysis and produce drafts that must be validated.
