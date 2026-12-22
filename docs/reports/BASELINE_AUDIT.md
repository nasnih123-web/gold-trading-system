# Increment 0 — Baseline Audit

Date: 2026-12-22 · Branch: `feature/roadmap-completion` (created from `origin/main`) · Auditor: Hark (automated agent)

## 1. Baseline

| Item | Value |
|---|---|
| Repository | https://github.com/nasnih123-web/gold-trading-system |
| Baseline commit (latest `origin/main` at audit time) | `6972943a69d57d0590a511cae0ab3428077cff94` — same as the mission's known base; nothing newer on `main` |
| Version | backend `app.__version__ = 1.0.0`, tag `v1.0.0` (pre-release) |
| CI on `main` @ 6972943 | run [50940228750](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50940228750) — **success** (backend, frontend, windows). Tag run [50940246825](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50940246825) — success |
| CI triggers | `push` to `main` and `v*` tags, `pull_request`, `workflow_dispatch`. A push to a feature branch does **not** start CI by itself; this branch uses `workflow_dispatch` on its own ref. |
| Architecture | Modular monolith: FastAPI + SQLAlchemy 2 + Alembic (SQLite desktop / PostgreSQL 17), React 19 + TypeScript + Vite, Tauri 2 shell with a PyInstaller sidecar. Kept as is. |

## 2. Test baseline (run locally in the Linux aarch64 sandbox)

| Suite | Command | Result | Evidence |
|---|---|---|---|
| Backend lint | `ruff check .` | PASS (0 issues) | `evidence/inc00/baseline_ruff.txt` |
| Backend types | `mypy app` | PASS (81 files, 0 issues) | `evidence/inc00/baseline_mypy.txt` |
| Backend tests (SQLite) | `pytest -q` | **232 passed, 13 skipped**, 0 failed | `evidence/inc00/baseline_pytest.txt` |
| Alembic on PostgreSQL 17.x (local) | `upgrade head; check; downgrade base; upgrade head` | PASS | `evidence/inc00/baseline_alembic_pg.txt` |
| Backend tests (PostgreSQL) | `GTS_TEST_PG_URL=… pytest -q -m postgres` | **13 passed** (the 13 SQLite skips) | `evidence/inc00/baseline_pytest_pg.txt` |
| Frontend types | `npm run typecheck` | PASS | `evidence/inc00/baseline_fe_typecheck.txt` |
| Frontend lint | `npm run lint` | PASS | `evidence/inc00/baseline_fe_lint.txt` |
| Frontend tests | `vitest run` | **52 passed** (4 files) | `evidence/inc00/baseline_fe_vitest.txt` |
| Frontend build | `npm run build` | CI-VERIFIED on main (run 50940228750); not re-run locally at baseline | — |
| Rust `cargo test` | — | NOT TESTED locally (no Rust toolchain in the sandbox); CI-VERIFIED on `windows-latest` in run 50940228750 | — |

The 13 skips are exactly the PostgreSQL re-runs (`GTS_TEST_PG_URL` unset); they pass on a real PostgreSQL 17.

## 3. KNOWN_ISSUES review

`KNOWN_ISSUES.md` lists 39 items. Open / not-done at baseline: #2 (GPU / Liquid Glass NOT TESTED), #3, #25, #34, #35, #38 (owner DECISION), #8 (flow canvas PARTIAL), #12, #13 (backtest PARTIAL), #16 (backend messages English only), #22 (E2E writes to the dev DB), #24 (no cloud), #29 (no streamed import), #32 (hard delete of datasets), #33 (`freezePrototype` off), #36 (no drawing tools / SMC), #37 (MT5 / Telegram / AI only mocked).

KNOWN_ISSUES has **no entry** for the risk-engine defects below; they are new findings of this audit.

## 4. Findings — risk engine and paper execution (verified in code)

All line numbers refer to commit `6972943`.

| # | Severity | Finding | Location |
|---|---|---|---|
| R1 | High | Risk gate uses **balance as equity**: `eq = balance(db, acc)`; unrealized P&L of open positions is ignored for risk %, loss limits and leverage. | `backend/app/services/trading.py:188` |
| R2 | High | **Aggregate risk uses the new order's contract spec** (`vpu` of the new symbol) for every open position, whatever its symbol, profile or currency. | `backend/app/services/trading.py:201-204` |
| R3 | High | **`maximum_drawdown` is stored but never enforced.** No high-water mark, no halt, no resume flow. It is only saved and required to confirm the policy. | `backend/app/models/entities.py:141`, `backend/app/api/routes/trading.py:56,154`; no reference in `services/trading.py` |
| R4 | High | **`max_volume` is not checked** on the order path (only in the size calculator). | `backend/app/services/trading.py:302-308` |
| R5 | High | **No margin / free-margin check** on the order path; only an optional leverage cap when a risk policy exists. Missing leverage / margin data is not reported as UNVERIFIED. | `backend/app/services/trading.py:225-232`, `place_order` 285-345 |
| R6 | High | **Pending orders are filled without any re-check** (risk, margin, max positions, volume, quote validity) and without an audit entry for the fill. | `backend/app/services/trading.py:398-411` |
| R7 | High | **Nothing calls `/execution/process`**: no frontend poll and no backend scheduler. Pending orders never fill and paper SL/TP never trigger unless the endpoint is called by hand. | `backend/app/api/routes/execution.py:277`; no caller in `frontend/src` or `backend/app` |
| R8 | Medium | **Idempotency race**: check-then-insert. Two concurrent requests with one key both pass the `SELECT` and the second fails the unique constraint with an unhandled `IntegrityError` (HTTP 500). | `backend/app/services/trading.py:291-295`, `:322-326` |
| R9 | Medium | **Max-positions race**: count-then-insert without a lock; concurrent orders can exceed `maximum_positions`. | `backend/app/services/trading.py:189-191` |
| R10 | Medium | **Double fill possible**: two concurrent `process_market` calls both read the same `PENDING` order and both fill it (no conditional status transition). Same for cancel vs fill. | `backend/app/services/trading.py:398-411`, `backend/app/api/routes/execution.py:201-215` |
| R11 | Medium | **Quotes never expire**: a MANUAL quote entered days ago is used for fills, unrealized P&L and equity. No validity check (bid > 0, ask ≥ bid). | `backend/app/services/quotes.py:25-44`, `trading.py:89-99` |
| R12 | Medium | Per-trade risk omits **slippage** and **expected swap**; spread is omitted on the order path although the size calculator includes it (two different numbers for the same trade). No swap fields exist in the contract spec. | `backend/app/services/trading.py:195` vs `backend/app/modules/instruments/contract.py:187-189` |
| R13 | Medium | Contract spec's `account_currency` is never compared with the **trading account's currency**; a USD spec is applied to an EUR account without conversion. | `backend/app/services/trading.py:61-77`, `:80-86` |
| R14 | Medium | Margin / leverage notional is converted with the **tick-value FX rate**, assuming quote currency = tick-value currency (stated as an assumption in a comment). | `backend/app/modules/instruments/contract.py:213`, `services/trading.py:227-229` |
| R15 | Low | Daily / weekly / monthly loss limits are rolling 24 h / 7 d / 30 d windows on realized P&L only, measured against balance; not documented as such. | `backend/app/services/trading.py:212-221` |
| R16 | Low | Without a stop loss, risk-per-trade is enforced only when `risk_per_trade` is set; there is no explicit "stop loss required" policy. | `backend/app/services/trading.py:208-209` |
| R17 | Low | Incomplete spec inside `risk_gate` becomes a *note* (order allowed) instead of a violation (fails open if reached). Currently masked because `place_order` calls `_vpu` first. | `backend/app/services/trading.py:205-206` |
| R18 | Low | `account_out` resolves the user via `get_or_create_owner` instead of the account's owner. | `backend/app/api/routes/execution.py:42-43` |
| R19 | Low | Idempotency key is unique across **all users** (global), so one tenant's key returns 409 to another. Acceptable for desktop; to revisit for multi-user (Increment 9). | `backend/app/models/entities.py:123` |

Other observations (not risk engine; carried to later increments): live-lock invariant holds (`/trading/orders` always 423, `live_status()` always appends `LIVE_ADAPTER_NOT_INCLUDED`, no broker order function exists); paper fills on DEMO quotes are labelled `price_source: DEMO`; swap is not accrued on open paper positions.

## 5. Plan for Increment 1

Fix R1–R18 in `services/trading.py` and a new `services/risk_engine.py`, with migration `0006`, tests for every item of mission §3.8, a Risk-page drawdown panel (state, halt, owner resume) and a backend paper-processing loop (R7). R19 is left to Increment 9 (tenant isolation) and recorded as OPEN.
