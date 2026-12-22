# Increment 1 — Risk Engine and Paper Trading

Branch `feature/roadmap-completion` · base `6972943` · Date 2026-12-22 · Mission spec §3.1–3.8

Status vocabulary (mission §14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.
Everything below runs on **paper accounts only**. Live trading remains locked (`LIVE_ADAPTER_NOT_INCLUDED`); no broker
code was added and no real order can be sent.

## 1. What changed

| Area | Files |
|---|---|
| New risk engine (equity model, quotes, FX, margin, per-trade risk, drawdown state, resume) | `backend/app/services/risk_engine.py` (new) |
| Order path, risk gate, pending revalidation, atomic transitions, cancel | `backend/app/services/trading.py` |
| Background paper loop (pending orders + SL/TP without a page polling) | `backend/app/services/paper_loop.py` (new), `backend/app/main.py`, `backend/app/core/config.py` (`GTS_PAPER_PROCESS_INTERVAL_SECONDS`, default 5 s, off in tests) |
| API | `backend/app/api/routes/execution.py` (equity/margin on accounts, cash flows move the HWM, cancel race, BUSY 503), `backend/app/api/routes/trading.py` (new policy fields, `GET /trading/risk/state`, `POST /trading/risk/resume`), `backend/app/api/routes/instruments.py` (swap fields; calculator margin FX) |
| Models / migration | `backend/app/models/entities.py`, `backend/alembic/versions/0006_risk_engine.py` (new table `account_risk_states`; `risk_configurations` + `daily_drawdown_limit`, `weekly_drawdown_limit`, `require_stop_loss`, `slippage_buffer_ticks`, `expected_holding_nights`, `quote_max_age_seconds`; `contract_specs` + `swap_long`, `swap_short`; `trading_accounts` + `lock_version`) |
| Contract maths | `backend/app/modules/instruments/contract.py` (swap fields; calculator margin uses the quote-currency FX when known) |
| Frontend | `frontend/src/features/RiskDrawdown.tsx` (new: drawdown/halt panel + owner resume), `Risk.tsx` (policy fields, stop-loss switch), `ContractSpecs.tsx` (swap inputs), `Accounts.tsx` + `Dashboard.tsx` (equity / margin show "—" + UNVERIFIED instead of a fabricated 0), `services/api.ts` |
| Tests | `backend/tests/test_inc01_risk_engine.py` (22 tests, new), `backend/tests/test_postgres.py` (13 of them re-run on PostgreSQL), `frontend/tests/risk-drawdown.test.tsx` (2, new) |

## 2. Model (documented, testable)

* **Quote validity**: bid > 0, ask ≥ bid, timezone-aware timestamp, not > 60 s in the future, age ≤ `quote_max_age_seconds` (default **300 s** when the owner has not set it). Stale / invalid / missing quote ⇒ no fill, no SL/TP trigger, no unrealized P&L, no equity.
* **Equity** = ledger balance (deposits, withdrawals, adjustments, realized P&L, commission, swap) + unrealized P&L of every open position, each with **its own** symbol spec (profile `account:<id>`, then `default`) and explicit FX into the account currency. Any unpriceable position ⇒ `status=UNVERIFIED`, `equity=null` (API and UI show "—", never 0).
* **Per-trade risk** = (|entry − stop| + spread + `slippage_buffer_ticks` × tick_size) × volume × value-per-price-unit + 2 × commission × volume + `expected_holding_nights` × max(0, −swap_side) × volume, all converted to the account currency. Same formula for every open position in **aggregate risk** (initial risk entry→stop; conservative: spread counted for open positions too).
* **Currencies**: tick value and swap in `tick_value_currency` (else spec `account_currency`); commission in spec `account_currency`; a spec with no currencies is taken to be in the trading account's currency (v1 assumption, stated). Margin notional is in the **instrument's quote currency** (IRR for Iranian instruments, USD for XAUUSD) and needs an explicit FX rate to the account currency.
* **Margin** = volume × contract_size × price × (margin_rate or 1/leverage) × FX. Free margin = equity − Σ margin of open positions (each its own spec at the current mid). Missing data ⇒ `MARGIN_INCOMPLETE` / `MARGIN_UNVERIFIED` and the order is **rejected**.
* **Drawdown** (`account_risk_states`, persisted): high-water mark only rises with VALID equity; deposits/withdrawals shift HWM and period starts by the same amount; day = UTC calendar day, week = ISO week in UTC; period start = first VALID equity seen in the new period. Breach of `maximum_drawdown` (overall, from HWM), `daily_drawdown_limit` or `weekly_drawdown_limit` (≥ limit) ⇒ halt with time, value, equity, reason, audit `risk.drawdown.halt` and a critical notification. Halt blocks new orders (423 `DRAWDOWN_HALT`) and cancels pending orders when they would activate. **Resume** = `POST /trading/risk/resume` with phrase `RESUME TRADING` (admin/owner only): refused while any breach is still active; daily/weekly clear in the next period; overall only with an explicit `reset_high_water_mark` (audited before/after). Emergency "resume" does not clear a drawdown halt.
* **Concurrency**: every order / fill / resume / state read starts with an `UPDATE trading_accounts SET lock_version = lock_version + 1` on the account row: a row lock on PostgreSQL, the RESERVED write lock on SQLite. Idempotency and max-positions checks run after it. The existing **unique constraint** on `orders.idempotency_key` is the final arbiter (`IntegrityError` inside a SAVEPOINT ⇒ replay or 409, never 500). Pending → FILLING/CANCELLED uses a conditional `UPDATE … WHERE status='PENDING'` (rowcount 1), so an order can be filled at most once; cancel uses the same transition.

Gate order on a new order: account lock → emergency stop → idempotency → drawdown halt → live/paper mode → instrument/spec/FX → volume (min/max/step, never adjusted) → quote validity → SL/TP levels → equity → margin/free margin → policy (stop-loss requirement, max positions, risk per trade, aggregate risk, loss limits, consecutive losses, leverage).

## 3. Status per mission item

| Item | Status | Evidence (test) |
|---|---|---|
| 3.1 Unified equity (balance, realized/unrealized, commission, swap, FX, quote time) | **FIXED** (R1, R11, R13) | `test_equity_includes_unrealized_pnl_and_risk_uses_equity`, `test_stale_or_invalid_quote_gives_no_equity_and_no_order`, `test_multi_currency_account_converts_risk_margin_and_commission` |
| 3.1 Swap *accrual* on open paper positions (nightly financing posted to the ledger) | **OPEN** — swap is in the spec, in per-trade risk and in equity if SWAP ledger rows exist, but the paper engine does not post nightly swap yet; rollover time is broker-specific (OWNER DECISION) | — |
| 3.2 Max drawdown: HWM, open+closed trades, breach detection, halt, time/value/reason, resume + owner re-approval, no reset on restart, daily/weekly/overall | **FIXED** (R3) | `test_drawdown_within_limit_then_breach_halts_and_owner_resume`, `test_daily_and_weekly_drawdown_reset_only_with_a_new_period`, `test_cash_flows_move_the_high_water_mark_not_the_drawdown`, `test_restart_keeps_emergency_stop_halt_and_high_water_mark` |
| 3.2 Period boundaries (UTC day / ISO week) and the 300 s quote-age default | **OWNER DECISION** — implemented, documented and configurable (age); owner may prefer broker server time / Tehran time for periods | — |
| 3.3 Risk per trade (SL distance, contract size, tick size/value, spread, commission, swap, slippage, account currency, FX, unit) — never another symbol's spec | **FIXED** (R12, R13) | `test_per_trade_risk_includes_spread_slippage_commission_and_swap`, `test_aggregate_risk_uses_each_positions_own_spec_and_currency` |
| 3.4 Aggregate risk per position with its own spec / profile / currency / FX / SL / volume / costs | **FIXED** (R2) | `test_aggregate_risk_uses_each_positions_own_spec_and_currency` (140.65 USD = 26.85 + 103.70 + 10.10, IR-GOLD18 converted IRR→USD) |
| 3.5 Margin & volume (max/min/step, leverage, margin rate, contract size, notional, free margin, equity, FX; never upsized; UNVERIFIED/INCOMPLETE) | **FIXED** (R4, R5, R14) | `test_insufficient_and_incomplete_margin_are_rejected`, `test_volume_above_max_or_below_min_is_refused_never_adjusted`, `test_size_calculator_margin_uses_quote_currency_fx` |
| 3.6 Pending revalidation (emergency, status/idempotency, quote, volume, margin, max positions, risk, reject/cancel, audit) | **FIXED** (R6) | `test_pending_order_is_revalidated_at_activation`, `test_pending_order_respects_emergency_stale_quote_and_max_positions`, `test_pending_is_cancelled_when_account_is_halted` |
| 3.6 Pending orders/SL/TP processed without a page polling | **FIXED** (R7) | `test_paper_loop_processes_stop_loss_without_any_page`; loop also ran in CI's live-backend Playwright job |
| 3.7 Idempotency unique constraint, atomic transaction, duplicates, no double fill, max-positions locking, SQLite + PostgreSQL | **FIXED** (R8, R9, R10) — concurrency tests on SQLite (local + CI) and PostgreSQL 17 (local + CI) | `test_concurrent_orders_idempotency_max_positions_and_single_fill[sqlite/postgres]`, `test_cancel_after_fill_is_refused`. Negative control: with the account lock disabled both variants fail (`evidence/inc01/inc01_negative_control_no_lock.txt`) |
| 3.7 Migration valid on both databases | **PASS** | `test_migration_0006_on_sqlite_upgrade_downgrade`; PostgreSQL `upgrade/check/downgrade/upgrade` in `evidence/inc01/inc01_alembic_pg.txt` and the CI backend job |
| 3.8 No-SL trades under a mandatory stop policy | **FIXED** (R16) | `test_no_stop_loss_under_mandatory_stop_policy` |
| 3.8 Restart in emergency state | **PASS** (already persisted; now tested) | `test_restart_keeps_emergency_stop_halt_and_high_water_mark` |
| 3.8 Regression on all existing tests | **PASS** | all 232 previous backend tests and 52 frontend tests still pass |
| Risk page shows drawdown state / halt / resume | **FIXED** | `frontend/tests/risk-drawdown.test.tsx` (2) |
| R15 Loss-limit windows | **FIXED** (documented: rolling 24 h/7 d/30 d of TRADE_PNL+COMMISSION+SWAP vs equity at window start) | existing `test_risk_gate_rejects_and_sl_tp_and_limit_orders` + code comment |
| R17 Incomplete spec inside the gate fails open | **FIXED** — gate raises / records a violation | `test_spec_required_and_never_upsized`, aggregate test (`CURRENCY_CONVERSION_REQUIRED`) |
| R18 `account_out` used the request owner | **FIXED** — uses the account's user | — |
| R19 Idempotency key unique across all users | **OPEN** — kept global (safe, never mixes tenants' orders); per-tenant scoping belongs to Increment 9 | — |
| Live trading lock | **PASS** — unchanged; `test_live_stays_locked_with_the_new_engine`, `test_live_is_locked_even_when_enabled` | — |
| Real-account / real-market verification | **NOT TESTED** — paper only, manual/DEMO quotes; no broker or data provider is configured (owner decision) | — |
| Accepted final risk-limit values | **OWNER DECISION** — no limit is pre-filled; fields stay empty until the owner sets and confirms them | — |

**Acceptance criterion (§3)** — "no order executes without passing every mandatory Risk Engine control": met for the paper engine. Market orders run the full gate before the fill; pending orders run it again at activation; there is no other fill path (`_fill` is only called from these two places, and live orders are refused before the gate).

## 4. Test results

| Suite | Result | Evidence file |
|---|---|---|
| ruff | PASS | `evidence/inc01/inc01_ruff.txt` |
| mypy (83 files) | PASS | `evidence/inc01/inc01_mypy.txt` |
| pytest SQLite (local) | **253 passed, 27 skipped, 0 failed** (skips = PostgreSQL-only re-runs) | `evidence/inc01/inc01_pytest_sqlite.txt` |
| Alembic PostgreSQL 17 (local) | upgrade → check → downgrade → upgrade PASS | `evidence/inc01/inc01_alembic_pg.txt` |
| pytest PostgreSQL 17 (local) | **27 passed, 0 failed** | `evidence/inc01/inc01_pytest_pg.txt` |
| Concurrency negative control | both variants FAIL without the lock (expected) | `evidence/inc01/inc01_negative_control_no_lock.txt` |
| frontend typecheck / lint | PASS | `evidence/inc01/inc01_fe_typecheck.txt`, `inc01_fe_lint.txt` |
| vitest | **54 passed** (5 files) | `evidence/inc01/inc01_fe_vitest.txt` |
| vite build | PASS | `evidence/inc01/inc01_fe_build.txt` |
| CI (GitHub Actions, `workflow_dispatch` on this branch) | **success** — run 50993132053 (§6) | `evidence/inc01/CI_RUNS.md` |

Baseline → now: backend 232 → 253 passed (+21 SQLite) and 13 → 27 on PostgreSQL (+14); frontend 52 → 54. No test was removed or weakened.

## 5. Behaviour changes the owner should know

1. A manual quote older than 300 s no longer fills orders, triggers SL/TP or values positions; re-enter the quote or set "Max quote age" on the Risk page.
2. Orders are rejected when margin cannot be computed (spec needs contract size and leverage or margin rate; cross-currency instruments need an FX rate to the account currency) or exceeds free margin.
3. Orders above the broker maximum volume are refused (previously accepted).
4. A drawdown halt survives restarts and needs the owner's resume; an overall halt needs an explicit high-water-mark reset.
5. Pending orders and paper SL/TP are now processed by the backend every 5 s (previously only when `/execution/process` was called, which no page did).

## 6. CI

All green on the final Increment 1 code: run [50993132053](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50993132053) at `19c0277` — backend (SQLite 253 passed / 27 skipped, PostgreSQL 17: 27 passed), frontend (vitest 54, build, Playwright with live backend), windows (pytest 253, vitest 54, cargo test, NSIS/MSI build, installed-app WebView2 smoke): **CI-VERIFIED**. Details: `docs/reports/evidence/inc01/CI_RUNS.md`.

## 7. Evidence hashes

See `docs/reports/evidence/inc01/SHA256SUMS.txt` (SHA-256 of every evidence file in that folder).
