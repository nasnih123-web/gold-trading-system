# API Contracts (v1)

Base: `http://127.0.0.1:8765/api/v1`. Auth: header `X-GTS-Token` (all routes except `/health/live`). OpenAPI at `/api/docs` (non-production).
JSON Schemas for core contracts are generated into `shared/schemas/*.schema.json` by `backend/scripts/export_schemas.py`.

| Method | Path | Auth | Response |
|---|---|---|---|
| GET | /health/live | no | `{"status":"ok"}` |
| GET | /health/system | yes | `SystemHealth` (phase, version, components, trading lock reasons) |
| GET | /market/instruments | yes | Instrument[] (DEMO, unknown specs null) |
| GET | /market/quotes | yes | quote[] with `data_quality:"DEMO"`, `is_demo:true` |
| GET | /market/candles/{symbol}?timeframe&count | yes | candles (DEMO); 404 unknown symbol |
| GET | /trading/lock | yes | TradingLock |
| POST | /trading/orders | yes | **423** `{"error":"TRADING_LOCKED","reasons":[...]}` |
| POST | /trading/emergency/{action} | yes | **423** `effect:"none"` |
| GET | /trading/risk | yes | RiskConfiguration with all nulls, enabled=false |

Contracts (Pydantic, `app/schemas/contracts.py`): MarketData, Instrument, Strategy, TradingSignal, Order, RiskConfiguration, SystemHealth. Validation rules: aware datetimes normalized to UTC, ask ≥ bid, order volume > 0, idempotency_key ≥ 8 chars, signal confidence 0..1, `extra="forbid"`.

## Phase 1 increment 1 additions
| Method | Path | Notes |
|---|---|---|
| GET | /strategies?include_archived | seeds 3 templates on first call |
| GET | /strategies/templates | template definitions |
| POST | /strategies/validate | `{valid, errors[]}` |
| POST | /strategies | `{name, definition, source_type?, source_code?}` → 201 |
| GET | /strategies/{id} | with version list |
| POST | /strategies/{id}/versions · /duplicate · /archive?archived= | immutable versions |
| POST | /backtests | `{strategy_version_id | definition, data_source DEMO|CSV, csv?, symbol, timeframe, bars, initial_capital, volume_lots, contract_size (required), spread, slippage, commission_per_lot, oos_fraction, monte_carlo_runs}` |
| GET | /backtests | last runs with metrics |
| PUT | /trading/risk/draft | saves draft; `enabled` stays false |

## Phase 1 increment 2 additions
| Method | Path | Notes |
|---|---|---|
| POST | /backtests | new optional fields: `sizing fixed|risk`, `risk_pct`, `min_lot`, `lot_step`, `max_lot`; response adds `skipped_signals`, `sizing` |
| POST | /backtests/walk-forward | backtest body + `grid {path: [values]}`, `objective profit_factor|expectancy|net_profit`, `min_trades`, `folds 2–10`, `train_ratio 1–6`. 422 on unknown path or > 200 combinations |

## Increment 3 additions
| GET | /instruments/specs · GET/PUT /instruments/{symbol}/spec · POST /instruments/{symbol}/position-size | see docs/INCREMENT_3_REPORT.md |

## Increment 4 additions
| POST | /datasets · /datasets/demo | import (mandatory data_class) / DEMO |
| GET | /datasets · /datasets/{id} · /datasets/{id}/candles | read |
| DELETE | /datasets/{id} | only if unused |
| POST | /backtests/{id}/reproduce | re-run from storage and compare hashes |
