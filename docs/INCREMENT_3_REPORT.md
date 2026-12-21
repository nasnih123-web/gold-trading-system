# Increment 3 — Broker-agnostic contract specifications, position sizing, margin, versioned Rule Builder

Date: 2026-12-21 (UTC). Branch `main`, local only (never pushed). No broker connection, no order, no deposit/withdrawal,
no paid service. Previous ZIPs are kept unchanged.

## 1. Scope (from the owner's instructions of 2026-12-21)
| Instruction | What was done |
|---|---|
| 1 Record, don't fix, earlier defects | `KNOWN_ISSUES.md` (25 items, with the increment that found each). No earlier defect was fixed in this increment. |
| 2 Keep architecture | Same stack and layout: FastAPI route + SQLAlchemy model + explicit Alembic migration + React feature component. No new framework, no parallel structure. |
| 4 Parametric contract spec | New `contract_specs` table and API: contract size, tick size, tick value, min / step / max volume, leverage, optional margin rate, spread, commission, account currency, source, VERIFIED/UNVERIFIED. |
| 5 No hard-coded capital, no guessing | Sizing uses only the spec, entry, stop and risk %. Missing fields → `INCOMPLETE_SPEC` + `UNVERIFIED`, no volume. Below minimum → `BELOW_MIN_VOLUME`, no volume (never upsized). Margin above equity → `INSUFFICIENT_MARGIN`. |
| 6 No look-ahead / leakage; separate test vs real | New test proves signals and closed trades before bar N are identical with and without bars after N, for all 3 templates. Results carry `data_source` (DEMO/CSV) and `contract_spec.verification`; DEMO and UNVERIFIED produce warnings. |
| 7 Versioned visual strategies | Rule Builder can load an existing strategy and save a new immutable version (`POST /strategies/{id}/versions`); exit groups are preserved; definitions it cannot show faithfully are refused. |
| 8 No trading | Unchanged: order routes still return 423; calculator states "analysis only — places no order". |

## 2. Files changed (from `git diff --stat`)
Backend: `alembic/versions/0003_contract_specs.py` (new), `app/modules/instruments/contract.py` (new), `app/api/routes/instruments.py` (new),
`app/api/routes/backtests.py`, `app/modules/backtesting/engine.py`, `app/models/entities.py`, `app/models/__init__.py`, `app/main.py`,
`tests/test_contract_and_leakage.py` (new), `tests/test_phase1_api.py`.
Frontend: `src/features/ContractSpecs.tsx` (new), `src/features/Risk.tsx`, `src/features/Backtest.tsx`, `src/features/RulesForm.tsx`,
`src/services/api.ts`, `tests/rules-form.test.ts`.
Other: `KNOWN_ISSUES.md` (new), `scripts/e2e-phase1c.mjs` (new), `docs/evidence/phase1-inc3.txt`, 8 screenshots in `docs/evidence/screenshots/phase1/p1c-*`.

## 3. New / changed API
| Method | Path | Notes |
|---|---|---|
| GET | /instruments/specs | every symbol with its saved spec or `exists:false`, plus missing fields |
| GET / PUT | /instruments/{symbol}/spec | PUT saves; `confirm_verified:true` needs every sizing + margin field and a `source`, else 422; any save without it → UNVERIFIED; audited |
| POST | /instruments/{symbol}/position-size | `{equity, entry, stop, risk_pct, include_costs}` → status, verification, volume, risk budget, loss per lot (spread + round-trip commission), risk at volume, risk of min volume, margin |
| POST | /backtests, /backtests/walk-forward | `contract_size` now optional when `use_saved_spec:true`; new optional `tick_size`, `tick_value`, `leverage`, `margin_rate`; response adds `contract_spec {source, verification}`, `skipped_margin` |

## 4. Tests actually run (full output: `docs/evidence/phase1-inc3.txt`)
| Check | Result |
|---|---|
| Backend pytest | **54 passed** (12 new: hand-computed sizing incl. costs and floor rounding, never-upsize, margin, max-volume cap, tick-value proportionality, verified flag, invalid input, tick-value vs contract-size equivalence in the engine, fixed-volume margin skip, no look-ahead, spec verification rules + audit, calculator endpoint, backtest with saved/inline spec) |
| ruff / mypy | clean / clean (60 files) |
| Alembic on PostgreSQL 17 | upgrade → downgrade to 0002 (table gone) → upgrade: 13 tables, `alembic_version=0003_contract_specs`; `alembic check`: no drift between models and migrations |
| Frontend tsc / eslint | clean (a type error in the new test file was found by tsc and fixed before commit) |
| Vitest | **50 passed** (4 new: definition ⇄ form mapping, round-trip of a stored version with exit groups, refusal of mixed ALL/ANY) |
| vite build | built |
| Playwright E2E EN + FA | calculator shows INCOMPLETE_SPEC before a spec; after saving fixture values: OK 0.09 lot UNVERIFIED; equity 500 → BELOW_MIN_VOLUME; confirm + source → VERIFIED; backtest with saved spec shows "Contract spec: VERIFIED"; Rule Builder saves "version 2"; 0 horizontal overflow; 0 console errors |
| cargo test (Tauri) | **NOT RUN** — Rust toolchain absent after a sandbox reset (KNOWN_ISSUES #23) |

The spec values used in tests and E2E (contract 100, tick 0.01/1, min 0.01, leverage 100, spread 0.3, commission 3.5) are labelled test fixtures, not broker facts.

## 5. PASS / FAIL / BLOCKED / NOT TESTED
| Item | Status | Evidence |
|---|---|---|
| Parametric contract spec stored and audited | PASS | pytest `test_contract_spec_verification_rules_and_audit`; migration output |
| Sizing from spec only, UNVERIFIED when incomplete, never upsized | PASS | `test_incomplete_spec…`, `test_below_min_volume_is_never_upsized`; E2E |
| Margin check (calculator and backtest) | PASS | `test_insufficient_margin…`, `test_fixed_volume_margin_check_skips_trades` |
| No look-ahead in signals / trades | PASS | `test_no_look_ahead_signals_and_trades_are_unchanged_by_future_bars` |
| Walk-forward train/test separation | PASS (Inc 2 test, still passing) | `test_walk_forward_uses_unseen_windows…` |
| Versioned strategies from Rule Builder | PASS | Vitest round-trip; E2E "Saved as version 2" |
| Broker / MT5 connection | BLOCKED | owner has not chosen a broker (intentionally not built) |
| Windows, installer, WebView2, real-GPU Liquid Glass, Tauri tests | NOT TESTED | KNOWN_ISSUES #1, #2, #23 |

## 6. Remaining problems
All open items are in `KNOWN_ISSUES.md`. New in this increment: #14 (no currency conversion), #18 (version keeps previous source_type; updated_at not bumped), #19 (exit groups not editable in Rule Builder), #20 (no per-broker profiles, no Iranian unit model), #21 (VERIFIED is self-attested).

## 7. Integrity
SHA-256 of key files: appended to `docs/evidence/SHA256SUMS.txt`. SHA-256 of the delivered ZIP is written next to it as
`gts-phase1-inc3.zip.sha256` (a file cannot contain its own hash).
