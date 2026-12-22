# Increment 8 — Phase 3 live-execution readiness (live stays LOCKED)

Branch `feature/roadmap-completion` · Date 2026-12-22 · Mission spec §10 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** the order-routing architecture now exists — a broker adapter contract, an order lifecycle state
machine with an explicit UNKNOWN state, a DB-persisted execution coordinator with reconciliation and restart recovery,
a Live Safety Gate with 14 checks and an audited, revocable owner approval workflow. **Live trading is still locked:**
there is no broker-specific adapter (`REAL_ADAPTERS = ()`), so the gate status is `LIVE_ADAPTER_NOT_INCLUDED` and
`allowed=false` under every input, including when the other 13 checks pass. Every broker interaction was tested
against an **in-memory SimulatorBroker (FIXTURE)** — not a broker, not a demo account. No real or demo order was sent.

## 1. Commits

| Commit | Content |
|---|---|
| `59b9387` | `modules/execution/broker.py` (contract), `lifecycle.py`, `simulator.py`, `coordinator.py`; `services/live_gate.py`; `api/routes/live.py`; `modules/audit/guard.py` (ORM append-only); models `BrokerOrder`, `LiveApproval`; migration `0011_live_readiness`; `tests/test_inc08_live_readiness.py` (28) |
| `df7743a` | Settings → Security: Live Safety Gate checklist + approval workflow (`features/LiveGate.tsx`); `frontend/tests/live-gate.test.tsx` (2) |
| `4cf6e3b` | gate `secure_secrets` also accepts the encrypted per-user DB store used in cloud mode (Increment 9) |
| this report commit | report, evidence, KNOWN_ISSUES #61–#64 |

## 2. Broker adapter architecture (§10.1)

| Item | Status | Evidence |
|---|---|---|
| Connect / Authenticate | PASS (contract + simulator) | `BrokerAdapter.connect()`, `authenticate(BrokerCredentials)` — credentials carry a secret *reference*, never the secret; `BrokerAuthError` |
| Account state | PASS (contract + simulator) | `AccountState` (currency, balance, equity, margin, free margin, leverage, trade_mode incl. SIMULATOR, as_of) |
| Symbol specification | PASS (contract) | `SymbolSpec` with `verification`; the simulator vouches for none (returns None) |
| Submit / Cancel | PASS (simulator) | `submit(BrokerOrderRequest)`, `cancel(client_order_id)`; `client_order_id` is the broker-side idempotency key |
| Order status / Position status / open orders | PASS (simulator) | `order_status()` returns None only for "broker does not know it"; `position_status()`, `open_orders()` |
| Reconciliation | PASS (simulator) | `ExecutionCoordinator.reconcile()` — §4 |
| Disconnect / Error handling | PASS (simulator) | `BrokerDisconnected`, `BrokerTimeout` → UNKNOWN; `BrokerRejected` → REJECTED; any other exception → UNKNOWN (fail closed) |
| Order lifecycle incl. UNKNOWN | PASS | `lifecycle.py`: NEW → SUBMITTING → ACCEPTED/PARTIALLY_FILLED/FILLED/CANCEL_REQUESTED/CANCELLED/REJECTED/EXPIRED/UNKNOWN; terminal states immutable; nothing leaves UNKNOWN except a broker-reported state (or the audited owner resolution); `test_lifecycle_state_machine` |
| Persisted intent before sending | PASS | row committed as NEW, then SUBMITTING, *then* the adapter is called; `test_restart_recovery_from_persisted_state` |
| Real broker adapter | **BLOCKED / OWNER DECISION** | not built: the broker is not chosen (§2 rule 6). Status stays `LIVE_ADAPTER_NOT_INCLUDED` |

## 3. Live Safety Gate (§10.2)

`GET /api/v1/live/gate` → `{allowed, status, checks[14], failed, real_adapters}`. All checks must pass.

| Check (§10.2 item) | Status | How it is evaluated |
|---|---|---|
| Owner Approval | PASS | an APPROVED, unexpired (30 d), unrevoked approval whose recorded risk confirmation equals the current one |
| Broker Verification | PASS (logic) | read-only broker connector reports CONNECTED |
| Account Verification | PASS (logic) | connected account login equals the approved `account_ref` |
| Provider Verification | PARTIAL | a market-data provider with persisted health CONNECTED (no cross-provider check — #64) |
| USER_VERIFIED / PROVIDER_VERIFIED specs | PASS | every approved symbol has a spec with that verification and all sizing fields |
| Complete approved risk policy | PASS | risk/trade, daily + weekly loss, max drawdown, aggregate risk, max positions, quote age set; enabled; stop loss required; owner-confirmed |
| Live Reconciliation | PASS (simulator) | a clean reconciliation of the approved account in the last 5 minutes |
| Emergency Stop | PASS | available and not engaged |
| Idempotency | PASS | DB unique constraint `uq_broker_orders_user_client_id` present (inspected at runtime) |
| Order State Recovery | PASS | no UNKNOWN / SUBMITTING / NEW broker orders |
| Audit Trail | PASS | append-only guard installed (ORM; DB triggers added in Inc 9) |
| Secure Secrets | PASS (logic) | broker password in the OS keychain (desktop) or the encrypted per-user DB store (cloud) — env vars do not count |
| Explicit Live Mode | PASS | owner's switch (typed phrase) is on |
| Live adapter | **BLOCKED** | class must be in `REAL_ADAPTERS` (empty) **and** `live_capable` at class level |
| No simple env flag can bypass | PASS | gate reads no environment (AST test `test_gate_and_coordinator_read_no_environment`); `GTS_TRADING_ENABLED=true/1/yes/on` refused by Settings (`test_gts_trading_enabled_is_refused_at_startup`); 8 other flag names change nothing (`test_environment_flags_cannot_open_the_gate[...]`) |
| Gate stays closed with everything else satisfied | PASS | `test_gate_stays_closed_when_everything_but_the_adapter_passes`: 13/14 green → `failed == ["live_adapter"]`; instance `live_capable=True` ignored; even listing the simulator class in REAL_ADAPTERS → `LOCKED`; `assert_live_allowed` raises and audits `live.gate_refused` |

### Owner approval workflow

| Item | Status | Evidence |
|---|---|---|
| Explicit | PASS | request (admin) → approve only by role `owner` with typed `I APPROVE LIVE TRADING ON <account>`; risk policy must be confirmed first |
| Audited | PASS | `live.approval_requested / granted / revoked`, `live.gate_refused` in the audit log |
| Revocable / expiring | PASS | `POST /live/approvals/{id}/revoke`; 30-day expiry; superseded on a new approval; invalid after a risk re-confirmation |
| UI | PASS | Settings → Security (checklist, request, approve with phrase, revoke); component tests en/fa |
| Tests | PASS | `test_approval_workflow_api`, `test_only_the_owner_role_can_approve` |

## 4. Reconciliation (§10.3) — simulator only

| Requirement | Status | Test |
|---|---|---|
| After disconnect, re-query order status from the broker | PASS | `test_lost_ack_goes_unknown_never_resends_and_reconciles` (UNKNOWN → FILLED from `order_status`) |
| Never send a duplicate | PASS | replay of the same id returns the stored row; `receipts[id] == 1` throughout; reconciliation never submits |
| Report ledger vs broker mismatch | PASS | `NOT_FOUND_AT_BROKER`, `ORPHAN_AT_BROKER`, `POSITION_MISMATCH`, `QUERY_FAILED`, `STATE_CHANGED` (`test_reconcile_reports_orphans_and_position_mismatch`) |
| Fail closed on uncertainty | PASS | new submissions refused (`FAIL_CLOSED`) while any order is UNKNOWN/SUBMITTING, no reconciliation ran, or the last one was not clean (`test_query_failure_fails_closed`, `test_never_received_stays_unknown_until_owner_resolution`) |
| Restart recovery | PASS | new session + coordinator recover SUBMITTING→FILLED and NEW→EXPIRED, no resend (`test_restart_recovery_from_persisted_state`; PostgreSQL: `test_postgres_coordinator_recovery_and_unique_client_id`) |
| Timeout, rejection, cancel paths | PASS | `test_timeout_is_unknown_then_reconciled`, `test_rejection_is_terminal_and_not_blocking`, `test_cancel_flow_and_lost_cancel_ack` |
| Against a demo/real broker | **NOT TESTED** | no broker chosen (#62) |

## 5. Security tests (§10.4)

| Item | Status | Evidence |
|---|---|---|
| All live-adapter tests on the simulator | PASS | `tests/test_inc08_live_readiness.py` uses only `SimulatorBroker` (FIXTURE) |
| No API route reaches an adapter | PASS | `test_no_api_route_can_reach_a_broker_adapter` + `evidence/inc08/inc08_no_live_adapter_grep.txt` |
| Audit log append-only (ORM) | PASS | `test_audit_log_is_append_only_in_the_orm` (update, delete, bulk update refused) |
| `client_order_id` unique per user (DB) | PASS | `test_client_order_id_unique_per_user_in_database` (SQLite) + PostgreSQL test |

## 6. Test counts

* `tests/test_inc08_live_readiness.py`: 27 passed on SQLite + 1 PostgreSQL test (`-m postgres`).
* Frontend: `tests/live-gate.test.tsx` 2 passed.
* Full backend suite after Increments 8+9 (local SQLite): **441 passed, 51 skipped** (baseline before Inc 8: 393 passed,
  49 skipped). Local PostgreSQL 17: 51 passed.
* CI (workflow_dispatch) on `df7743a`: run 51020496231 — backend (SQLite + PostgreSQL 17), frontend, windows **all
  green** (CI-VERIFIED). Run 51025565460 on the Increment 9 head `eea1680` (backend, frontend, deploy, windows) is also all green — `evidence/inc08/CI_RUNS.md`.

## 7. Database

Migration `0011_live_readiness`: new tables `broker_orders` (unique `(user_id, client_order_id)`, index
`(user_id, state)`) and `live_approvals`. Upgrade/downgrade on SQLite and PostgreSQL; `alembic check` clean.

## 8. Remaining / owner decisions

* **OWNER DECISION:** broker and account country (then: a broker-specific adapter, demo-account tests, and only then a
  separate, explicit owner approval to list it in `REAL_ADAPTERS`).
* NOT TESTED: any broker other than the simulator (#62). OPEN: manual resolution of NOT_FOUND orders (#63), provider
  verification depth (#64).

## 9. Evidence (`docs/reports/evidence/inc08/`, SHA-256 in `SHA256SUMS.txt`)

* `inc08_pytest_simulator.txt` — verbose pytest output of the Increment 8 tests.
* `inc08_no_live_adapter_grep.txt` — no API module references an adapter; `REAL_ADAPTERS` is empty.
