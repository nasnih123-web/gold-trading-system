# Increment 4 — Chart drawing tools and SMC detectors

Branch `feature/roadmap-completion` · Date 2026-12-22 · Mission spec §6 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** the chart now has ten working drawing tools whose drawings live in the database (per user, account
scope, symbol and timeframe), and eight SMC overlays computed by independent backend detectors on **closed candles only**.
Every detector has a written definition (`docs/algorithms/SMC.md`) and prefix-equality tests proving no look-ahead and no
repainting. The detectors were **not** validated on real market data: the repo holds no real dataset with provenance, so
the integration test runs on the labelled synthetic FIXTURE file (NOT TESTED on real data). Labels are presented as
heuristic analysis, never as market truth or a signal.

## 1. Commits

| Commit | Content |
|---|---|
| `454f770` | SMC detector package `backend/app/modules/smc/` + `tests/test_inc04_smc.py` (38 tests) |
| `168a5b2` | Drawings API + SMC endpoint `backend/app/api/routes/chart.py`, models, migration `0009_chart_builder`, `tests/test_inc04_chart_api.py` (5) |
| `ec723a8` | (shared with Inc 5) router registration in `app/main.py`; PostgreSQL re-runs `tests/test_inc04_05_postgres.py` |
| `5e6c477` | Chart page: drawing toolbar/panel, SMC toggles, EChart click → data coordinates; `frontend/tests/chart-drawings.test.tsx` (6) |
| this report commit | `docs/algorithms/SMC.md`, this report, evidence, KNOWN_ISSUES #36/#50–#52 |

## 2. Drawing tools (§6.1)

| Item | Status | Evidence |
|---|---|---|
| Horizontal, trend, vertical, rectangle, ray, Fib retracement, Fib extension, text, price label, S/R zone | FIXED | `chart.py` `SHAPE` (anchors + required coords per kind), `drawings.ts` `drawingSeries` renders each; test `test_drawings_crud_all_kinds_persist_and_scope`, vitest "renders every kind" |
| Create (click-to-place) | FIXED | `applyClick` state machine + `EChart.onDataClick` (pixel → category/value); vitest "collects the anchors each tool needs" |
| Edit (colour, width, dash, label text, prices) | FIXED | `DrawingPanel`; `PUT /chart/drawings/{id}`; vitest "edits style / visibility / price" |
| Move | PARTIAL | Move button + click moves the whole drawing by its first anchor (`translate`), or edit prices numerically; no free-hand anchor drag on the canvas (#52) |
| Delete | FIXED | `DELETE /chart/drawings/{id}` (audited); tests |
| Save / restore from the DB (not browser memory) | FIXED / CI-VERIFIED | table `chart_drawings` (migration 0009); API tests on SQLite and PostgreSQL (CI backend job) |
| Show / hide | FIXED | `visible`, `include_hidden=false` filter; hidden drawings are not rendered (vitest) |
| Bound to symbol + timeframe | FIXED | list filtered by both; test asserts other symbol/timeframe return nothing |
| Owned by user and account | FIXED | `user_id` from the session owner; optional `account_id` must belong to the user (404 otherwise); account scope selector on the page; `test_drawings_are_owned_by_account` |
| Lost-update protection | FIXED | `revision`; stale revision → 409 |
| Validation | FIXED | anchors per kind, tz-aware times, finite prices, `#rrggbb`, width 1–8, timeframe whitelist, symbol pattern, 500 drawings per chart; `test_drawing_validation` |
| Real mouse interaction in WebView2 | NOT TESTED | jsdom mocks ECharts; Playwright screenshots in CI do not click the chart |

## 3. SMC detectors (§6.2)

Definitions: `docs/algorithms/SMC.md`. All modules are pure functions; `analyze.py` combines them.

| Detector | Status | Module | Notes |
|---|---|---|---|
| Swing high / low | FIXED | `swings.py` | fractal, length n, confirmed at i+n |
| HH / HL / LH / LL (+EQH/EQL) | FIXED | `structure.py` | vs previous swing of the same kind |
| BOS / CHoCH | FIXED | `structure.py` | close beyond the last confirmed unbroken swing; CHoCH = against the trend |
| FVG bull/bear, range, created time, filled/unfilled, mitigation | FIXED | `fvg.py` | state UNFILLED → MITIGATED → FILLED, `fill_pct` |
| Order Block bull/bear, range, documented formation rule, validity/invalidation | FIXED | `order_blocks.py` | last opposite candle between broken swing and break; ACTIVE / MITIGATED / INVALIDATED |
| Equal highs / lows | FIXED | `liquidity.py` | consecutive swings within tolerance |
| Liquidity sweep | FIXED | `liquidity.py` | wick through a swing level, close back |
| Premium / discount | FIXED | `zones.py` | latest confirmed dealing range |
| Session high / low | FIXED (limited) | `zones.py` | fixed UTC windows, ≤ H1, no DST (#51) |
| Closed candles only; separate provisional mode | FIXED | `common.closed_only`, `analyze(provisional=)` | provisional events flagged |
| Heuristic labelling | FIXED | `DISCLAIMER`, `heuristic: true` in API, warning text on the page | |
| Chart overlay with toggles | FIXED | `smcSeries`, 8 toggles on the Chart page | vitest "draws SMC overlays … only for enabled toggles" |

## 4. SMC tests (§6.3)

| Required test | Status | Where |
|---|---|---|
| Synthetic structured unit data per detector | PASS | `test_swings_*`, `test_structure_*`, `test_wick_through_*`, `test_fvg_*`, `test_order_block_*`, `test_equal_highs_*`, `test_premium_discount_and_session_levels` |
| Real-provenance integration data | NOT TESTED | no real dataset with provenance exists in the repo; `test_integration_on_provenance_labelled_fixture_dataset` and the API test run on the **FIXTURE** file `docs/evidence/fixtures/fixture-xauusd-h1.csv` (synthetic, labelled) (#50) |
| Boundary | PASS | `test_boundaries_empty_tiny_and_flat` (8 detectors), unsorted input, unknown detector, min-size edge, touching candles |
| Repainting | PASS | `test_no_repainting_state_only_moves_forward` (FVG, OB) + prefix equality of defining fields |
| Look-ahead | PASS | `test_no_lookahead_prefix_equals_full_run_filtered` (8 detectors × 2 seeds × every 7th prefix), `test_closed_only_excludes_the_forming_bar…` |
| Timeframe change | PASS | `test_timeframe_change_resample_is_complete_buckets_only…`, API `timeframe=H4` |
| Concurrent multi-symbol | PASS | `test_concurrent_multi_symbol_runs_are_independent` (8 threads, 2 symbols) |

## 5. Database

Migration `0009_chart_builder` (shared with Increment 5): `chart_drawings`, `strategy_graphs`, three nullable columns on
`strategy_versions`. Upgrade/downgrade on SQLite: `test_migration_0009_on_sqlite_upgrade_downgrade`. PostgreSQL 17:
`alembic upgrade head / check / downgrade base / upgrade head` in the CI backend job (CI-VERIFIED) and locally
(`evidence/inc04/inc04_05_alembic_pg_local.txt`).

## 6. Test counts and CI

* Backend SQLite full suite: 361 passed, 40 skipped (skips = PostgreSQL-only tests). PostgreSQL: 40 passed.
* Increment 4 tests: 43 (38 SMC unit/property + 5 API/migration), 4 re-run on PostgreSQL.
* Frontend vitest: 71 passed (6 new chart tests).
* CI run [51007134025](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51007134025) on `7fef221`: backend, frontend and windows **success** (CI-VERIFIED); details `evidence/inc04/CI_RUNS.md`.

## 7. Remaining / owner decisions

* #50 NOT TESTED on real data — needs an owner-declared REAL dataset (or a data provider, OWNER DECISION from Inc 2).
* #51 Session definition (UTC fixed vs exchange-local DST) — OWNER DECISION if it matters for the owner's trading.
* #52 Free-hand anchor dragging and a mouse test in a real WebView2 — PARTIAL / NOT TESTED.
* Default parameters (swing length 2, tolerance 0.03 %, FVG min size 0) are judgement values, not tuned.
