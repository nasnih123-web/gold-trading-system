# Independent review — findings, fixes and status

- Review: independent read-only review required by mission §16, on head `51de2eff9c14ced60d87953cfe6fd70b3bd860ca`
  (PR [#1](https://github.com/nasnih123-web/gold-trading-system/pull/1), draft). Verdict: **CHANGES REQUESTED** —
  2 blocking findings (B1, B2) and 9 non-blocking ones (N1–N9).
- Fixes: commits on `feature/roadmap-completion` after `51de2ef`, each small, scanned with gitleaks and pushed on its own.
  `main` was not touched; nothing was merged, tagged or released; the PR stays a draft.
- Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

## Blocking findings

| # | Finding | Fix | Commit(s) | Status |
|---|---|---|---|---|
| B1 | Cross-tenant use of another user's strategy version: `POST /backtests`, `POST /backtests/walk-forward` (`backtests.py` `_definition`) and `POST /signals/scan` (`execution.py`) looked the version up without an owner check; the PoC leaked A's rule text and stored A's definition under B. "Tenant isolation FIXED" and "tenant tests over every route" were overstated. | New `app/services/ownership.py` (`owned_version` checks `StrategyVersion → Strategy.user_id`, `owned_strategy`); used by `_definition` and `scan`. **Audit of every route that takes a resource ID** found one more: `POST /execution/orders` accepted another user's `strategy_id` (now 404). Every other ID route already checked ownership (datasets, uploads, accounts, ledger entries, orders, positions, drawings, graphs, forward runs, backtest / walk-forward runs, live approvals, sessions, notifications; news `item_ids` are filtered to the caller's rows). Foreign IDs answer **404**. | `014f5fb` | **FIXED** |
| B1 test | No systematic tenant test | `backend/tests/test_review_tenant_isolation.py`: `test_every_id_route_is_covered` enumerates the app's routes and every path / query / body parameter that carries a UUID (or a list of IDs) and **fails if a route is neither covered nor exempt with a reason**; `test_user_b_is_refused_every_resource_of_user_a` creates one of every resource for user A and calls each route/parameter as user B (role owner, so role gates cannot mask the check) with A's ID → 404 (list filters → B's own empty list), then checks A's data is untouched and that no signal was stored under A's strategy; `test_review_poc_cross_tenant_strategy_version_is_refused` is the reviewer's PoC as a regression test. Verified to fail on the old code (4 failures: backtests, walk-forward, scan, order `strategy_id`). Exempt by design: admin user management `/auth/users/{uid}…` (installation administration, admin/owner only; KNOWN_ISSUES #81). | `599ade0` | **FIXED** |
| B1 wording | "Tenant isolation FIXED", "RBAC and tenant isolation tests over every route" | Reworded in `INCREMENT_09_CLOUD.md`, `CHANGELOG.md`, `docs/SECURITY.md` and the final report: authentication and viewer-RBAC tests enumerate every route; tenant isolation is tested over every route that takes a resource ID. | `9093737`, final-report commit | **FIXED** |
| B2.1 | MSI ProductVersion `1.1.0.1` recorded as "accepted by the owner" | Back to **OWNER DECISION (pending)** in the final report (§8, §10 row 17), `INCREMENT_10_RELEASE.md`, `KNOWN_ISSUES.md` #73, `RELEASE_NOTES.md` and the PR body. The build keeps `1.1.0.1` (`desktop/src-tauri/tauri.conf.json` `bundle.windows.wix.version`) because Windows Installer needs a numeric version; it is labelled a pending proposal. | `9093737`, final-report commit, PR body | **FIXED (wording)** / **OWNER DECISION (pending)** |
| B2.2 | ECharts advisory exception GHSA-fgmj-fm8m-jvvx recorded as "accepted by the owner"; the npm audit gate was green only because of it | **No exception needed any more:** echarts upgraded 5.6.0 → **6.1.0** (the fixed version); typecheck, ESLint, vitest (88 passed, 15 files) and `vite build` green; `npm audit --omit=dev`: 0 advisories. The exception was deleted (`scripts/release/npm-audit-exceptions.json` → `[]`). The gate now only honours an exception that carries the owner's recorded approval (`owner_approved_by`, `owner_approved_at`); an agent-proposed one fails as **PENDING OWNER DECISION** (`backend/tests/test_review_npm_audit_gate.py`). Frontend guard: echarts ≥ 6.1.0 (`frontend/tests/release-audit.test.ts`). Docs reverted from "accepted by the owner". | `30603a0`, `de7ac28`, `9093737` | **FIXED** |
| B2.3 | §10 heading "none was made on the owner's behalf" contradicted rows 17–18 | Rows corrected (17 pending, 18 resolved by the upgrade); heading now states that every decision is pending. | final-report commit | **FIXED** |

## Non-blocking findings

| # | Finding | Fix | Commit(s) | Status |
|---|---|---|---|---|
| N1 | `ExecutionCoordinator.submit` reached `adapter.submit()` without the Live Safety Gate | `submit()` and `cancel()` call `live_gate.assert_live_allowed()` for every adapter except the exact `SimulatorBroker` class (FIXTURE), **before** any intent is persisted and before the adapter is called; refusal → `CoordinatorError("LIVE_LOCKED")` with the failed checks. `reconcile()` only reads. Tests: a non-simulator adapter is refused, never called, no `BrokerOrder` row, `live.gate_refused` audited; cancel gated; the simulator still fills. | `2d8acc4` | **FIXED** |
| N2 | MT5 read-only guard used `assert` (stripped by `python -O`) | Explicit `MT5Error("READ_ONLY_VIOLATION")` before the terminal is touched. Tests: four non-read names refused with no package call; a subprocess under `python -O` still refuses. | `5a2955c`, `4012027` | **FIXED** |
| N3 | `GTS_REQUIRE_TLS=false` accepted in cloud production | `Settings._cloud_rules` refuses `require_tls=False` when `deployment_mode=cloud` and `env=production` (keyword or environment variable); cloud dev/test may still opt out. Test added. | `3e50120` | **FIXED** |
| N4 | Migration 0012 downgrade failed half-way once two users shared an idempotency key | The downgrade first looks for keys used by more than one order and, if any exist, raises a clear `RuntimeError` (count, sample keys, how to resolve) **before changing anything**; no order row is rewritten or deleted by a migration. Test: refused with data kept and 0012 constraints intact, then succeeds once the duplicate is resolved (SQLite locally; PostgreSQL in CI). | `aa51407` | **FIXED** |
| N5 | Final report cited a stale CI run (51181928191 on `d0733f7`) | The final report now cites the reviewed-head runs (51185034107, 51185049870 on `51de2ef`) and the review-fix runs below. | final-report commit | **FIXED** |
| N6 | Empty evidence file `evidence/inc10/sbom_run51181928191/backend/pip-audit.txt` (0 bytes) | Removed (and from both `SHA256SUMS.txt`); `evidence/inc10/pip_audit_ci_run51185049870.txt` holds the verbatim pip-audit verdict of the reviewed-head run ("No known vulnerabilities found", job 158099150652, log lines 496/513/575) with its provenance. | `0907087` | **FIXED** |
| N7 | Paper fills on DEMO quotes; equity / P&L built on DEMO prices not flagged | Backend: the price source of every fill and close is recorded; the equity snapshot, account, position and portfolio-summary payloads carry `provenance` (`DEMO` if any price was DEMO), `demo_derived`, `price_sources` and a warning. UI: DEMO badge / notice on equity and P&L (Accounts, Dashboard, Trading desk, Trades, Risk drawdown panel). Tests: backend end-to-end (DEMO fill → DEMO; close on MANUAL keeps DEMO; MANUAL-only account not DEMO; currency total DEMO) and two UI tests. | `c1e55c3`, `26fd2c1` | **FIXED** |
| N8 | ~18,000 added lines are evidence (SBOM JSON) | Not changed: removing committed evidence would change the evidence hashes recorded in the reports; listed for the owner as KNOWN_ISSUES #82. | — | **OPEN (owner preference)** |
| N9 | Diff size (283 files, 59 commits) | Not a code defect. Review increment by increment using the per-increment reports; this fix set is 13 small commits. | — | **OPEN (advice)** |

## Tests after the fixes

| Suite | Reviewed head `51de2ef` | Review-fix head |
|---|---|---|
| Backend pytest, SQLite | 446 passed, 52 skipped | **464 passed, 52 skipped** (local sandbox; CI below) |
| Backend pytest, PostgreSQL 17 | 52 passed | 52 (CI below) |
| Frontend vitest | 85 passed (15 files) | **88 passed (15 files)** |
| ruff / mypy | PASS | PASS (123 source files) |
| Frontend typecheck / ESLint / build | PASS | PASS |
| npm audit gate | 1 advisory, accepted by an unapproved exception | **0 advisories, 0 exceptions** |

New tests: 18 backend (3 tenant isolation, 3 coordinator gate, 5 MT5 guard, 1 TLS, 1 DEMO provenance, 5 npm gate; the
migration test gained the duplicate-key downgrade case) and 3 frontend (echarts ≥ 6.1.0 guard, 2 DEMO badge).

## CI

| Run | Head | Result |
|---|---|---|
| [51185034107](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51185034107) (dispatch) / [51185049870](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51185049870) (pull_request) | `51de2ef` (reviewed head) | green: backend, frontend, deploy, windows |
| [51195492558](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51195492558) (workflow_dispatch) | `0907087` (all code, test and evidence fixes) | **green: backend, frontend, deploy, windows** — backend job 158125058158: ruff "All checks passed!", SQLite **464 passed, 52 skipped**, PostgreSQL 17 **52 passed, 464 deselected** (includes the 0012 duplicate-key downgrade test on PostgreSQL), pip-audit "No known vulnerabilities found"; frontend job 158125057741: npm audit gate **"0 advisories, 0 not accepted"**, vitest **88 passed (15 files)**; windows job 158125058254: backend 464 passed / 52 skipped, vitest 88, `cargo test` 3 passed, installer upgrade "UPGRADE OK: schema 0013_user_secrets, … 22 v1.0.0 tables kept all rows (636 rows)", "UNINSTALL OK"; deploy green |
| [51195491556](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51195491556) (pull_request) | `0907087` | backend, frontend, windows green; `deploy` failed on a runner problem ("failed to bind host port 0.0.0.0:443/tcp: address already in use", before any app code ran — the same infrastructure failure seen on the reviewed head); the same commit's dispatch `deploy` is green |
| final report head | — | workflow_dispatch and pull_request runs on the head that adds this file are linked in the PR description |

## Still open after these fixes

- OWNER DECISION: MSI version scheme (#73) and all other decisions in the final report §10; merge, tag and release.
- NOT TESTED: echarts 6 charts were checked by unit tests, build and CI Playwright screenshots only — no manual visual
  review on Windows; MSI upgrade (#73); everything on real hardware / real services (final report §6).
- OPEN: evidence bloat (N8, #82); admin scope across users (#81, with #66).
