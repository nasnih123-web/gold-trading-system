# Increment 4 — Historical data store, data classes, data-quality report, reproducible backtests

Date: 2026-12-21 (UTC). Branch `main`, local only. Roadmap item: Phase 1 "historical data store".
No broker connection, no order, no deposit/withdrawal, no paid service. Increment 3 is recorded as accepted progress.
Previous ZIPs and reports are kept unchanged.

## 1. What was built
| Area | Delivered |
|---|---|
| Data store | `market_datasets` + `market_candles` (migration `0004`). Datasets are immutable, owned, and stored once per content (dedupe by canonical hash). Candle prices are `Numeric(28,10)`. |
| Data classes | Every dataset is **DEMO** (deterministic generator), **FIXTURE** (test data) or **REAL** (owner-declared real export). The class is mandatory on import (no default) and fixed per content (same candles cannot be stored as both FIXTURE and REAL → 409). Inline CSV backtests are labelled **UNDECLARED** and are not stored. |
| Data quality | Import report: bar count, declared vs. observed bar spacing, weekend gaps vs. other gaps (with examples), largest gap, flat bars, warnings. |
| Hashes | `file_sha256` (raw upload) and `data_sha256` (canonical candles exactly as the engine reads them; identical after a PostgreSQL round-trip). |
| Reproducibility | Each stored run records `engine_version` (1.4.0), `data_sha256`, `config_sha256` (request + resolved engine config + strategy definition) and `result_sha256` (metrics, IS/OOS, monthly, Monte Carlo, trades). `POST /backtests/{id}/reproduce` re-runs from storage and compares; data tampering is detected. A dataset used by a stored run cannot be deleted. |
| UI | New **Historical Data** page (import with mandatory class and source, DEMO dataset, list, quality panel, hashes, delete-if-unused). Backtest Lab: "Stored dataset" source, class badge on results, Reproducibility card with **Re-run & compare**. |
| KNOWN_ISSUES.md | The 8 owner-flagged items are marked and summarised at the top; 7 new items (#26–#32) added. No earlier defect was fixed. |

## 2. Files changed
Backend: `alembic/versions/0004_market_datasets.py` (new), `app/api/routes/datasets.py` (new), `app/modules/market_data/store.py` (new),
`app/api/routes/backtests.py`, `app/modules/backtesting/engine.py` (ENGINE_VERSION only), `app/models/entities.py`, `app/models/__init__.py`,
`app/main.py`, `tests/test_datasets_repro.py` (new), `tests/conftest.py` (test client exposes its engine for the tamper test).
Frontend: `src/features/Datasets.tsx` (new), `src/features/Backtest.tsx`, `src/app/App.tsx`, `src/app/nav.tsx`, `src/i18n/index.tsx`,
`src/services/api.ts`, `tests/app.test.tsx`.
Other: `KNOWN_ISSUES.md`, `scripts/e2e-phase1d.mjs` (new), `docs/evidence/phase1-inc4.txt`, `docs/evidence/fixtures/fixture-xauusd-h1.csv`
(synthetic sine file used by E2E — FIXTURE, not market data), 8 screenshots `docs/evidence/screenshots/phase1/p1d-*`.

## 3. API
| Method | Path | Notes |
|---|---|---|
| POST | /datasets | `{symbol, timeframe, data_class FIXTURE|REAL, source_label, filename?, csv}` → 201 with validation report; `duplicate:true` for identical content; 409 if the same content exists with another class |
| POST | /datasets/demo | stores deterministic DEMO candles |
| GET | /datasets · /datasets/{id} · /datasets/{id}/candles?offset&limit≤5000 | read |
| DELETE | /datasets/{id} | 409 while any stored backtest uses it; audited |
| POST | /backtests | `data_source DATASET` + `dataset_id`; response adds `data_class`, `dataset_id`, `reproducibility{engine_version, data_sha256, config_sha256, result_sha256, reproducible_from_storage}` |
| POST | /backtests/{id}/reproduce | re-run from storage → `reproducible`, `data_match`, `result_match`, hashes then/now, engine versions; 409 NOT_REPRODUCIBLE for inline CSV or pre-Increment-4 runs |
| POST | /backtests/walk-forward | accepts DATASET; returns `data_class` and data/result hashes (not stored — KNOWN_ISSUES #31) |

## 4. Tests actually run (raw output: `docs/evidence/phase1-inc4.txt`)
| Check | Result |
|---|---|
| Backend pytest | **60 passed** (6 new: weekend vs. real gap detection and timeframe mismatch; canonical hash stability/sensitivity; import with mandatory class, dedupe, class conflict, candle read, DEMO dataset; dataset backtest deterministic twice incl. Monte Carlo, reproduce = identical, delete blocked, **tampered candle detected**; DEMO reproducible and inline CSV not; timeframe mismatch rejected and unused dataset deletable) |
| ruff / mypy | clean / clean (62 files) |
| Alembic on PostgreSQL 17 | downgrade to 0003 removes both tables and the 3 hash columns; upgrade restores; head `0004_market_datasets`; `alembic check`: no drift |
| tsc / eslint | clean |
| Vitest | **52 passed** (new: `/data` route renders; import disabled offline and no default data class) |
| vite build | built |
| Playwright E2E EN + FA (live FastAPI + PostgreSQL 17) | import blocked until a class is chosen; FIXTURE + DEMO stored; non-weekend gap reported; backtest on stored DEMO and FIXTURE datasets → **"REPRODUCED — identical result"** using PostgreSQL-stored candles; FIXTURE warning shown; 0 overflow; 0 console errors |
| cargo test (Tauri) | **NOT RUN** — Rust toolchain absent (KNOWN_ISSUES #23) |

## 5. PASS / FAIL / BLOCKED / NOT TESTED
| Item | Status |
|---|---|
| Immutable historical datasets with content hash | PASS |
| DEMO / FIXTURE / REAL / UNDECLARED separation in storage, API and UI | PASS |
| Data-quality report (gaps, timeframe, flat bars) | PASS |
| Backtest reproducibility from storage (SQLite tests and PostgreSQL E2E) | PASS |
| Tamper detection | PASS (SQLite test) |
| Real-provider verification of REAL data | BLOCKED — no provider chosen (KNOWN_ISSUES #21) |
| Broker / MT5 import | BLOCKED — no broker chosen |
| Windows / Tauri / GPU | NOT TESTED |

## 6. Remaining problems
See `KNOWN_ISSUES.md` (32 items). New this increment: #26 (look-ahead test coverage, owner-flagged), #27 (Sharpe on ruined paths — seen on DEMO: 7 trades, 0 % wins, Sharpe 1.18), #28 (no server-time-zone conversion on import), #29 (single-request import, no partitioning), #30 (pre-Inc-4 runs not reproducible; engine-version change not blocking), #31 (walk-forward results not stored), #32 (Iranian unit model, hard delete).

## 7. Integrity
Key-file SHA-256 values appended to `docs/evidence/SHA256SUMS.txt`. ZIP hash in `gts-phase1-inc4.zip.sha256` next to the ZIP.
