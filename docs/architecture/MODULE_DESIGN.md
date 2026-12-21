# Module Design (backend/app/modules)

Each module has `interfaces.py` with a `typing.Protocol`. Phase 0 provides interfaces only (plus `analytics/metrics.py`, which is real and tested).

| Module | Interface | Responsibility | Depends on |
|---|---|---|---|
| market_data | `MarketDataProvider` | ingest/validate ticks & candles; stamp provider + quality | instruments |
| instruments | `InstrumentRepository` | symbol specs; unknown values remain null | — |
| strategies | `StrategyRepository` | lifecycle, immutable versions | — |
| strategy_builder | `StrategyCompiler` | parse Pine/MQL5/DSL/NL → internal definition; **never executes** | strategies |
| backtesting | `BacktestEngine` | deterministic replay, costs, slippage | market_data, strategies |
| optimization | `Optimizer` | parameter search with walk-forward/OOS guards | backtesting |
| execution | `BrokerAdapter` | submit/cancel/reconcile (Phase 3) — **no implementation exists** | risk_management |
| risk_management | `RiskEngine` | independent pre-trade gate; AI cannot bypass | portfolio |
| portfolio | `PortfolioSource` | accounts, positions, balances | — |
| ai | `LLMProvider` | provider-agnostic gateway (OpenRouter, Groq); timeouts, retries, circuit breaker; not in tick path | — |
| news | `NewsSource` | calendar & headlines with source | — |
| notifications | `Notifier` | in-app, Telegram | — |
| analytics | `MetricsCalculator` + `metrics.py` | win rate, PF, expectancy, MDD, Sharpe (returns None when undefined) | — |
| audit | `AuditSink` | append-only security/config/trading events | — |

Rule: execution must call risk_management; strategy/ai modules can only produce *signals*, never orders.
