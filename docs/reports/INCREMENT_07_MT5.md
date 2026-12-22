# Increment 7 — MT5 read-only connector hardening

Branch `feature/roadmap-completion` · Date 2026-12-22 · Mission spec §9 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** `backend/app/modules/connectors/mt5.py` was rewritten so that CONNECTED is only ever reported after
a validated response, stale states are re-validated, disconnects and terminal restarts are detected and recovered, and
the terminal link is released. Everything was tested against a **FIXTURE fake `MetaTrader5` module**
(`backend/tests/fixtures/fake_mt5.py`) — that is not a terminal and not a broker. **The real read-only demo test (§9
second package) is BLOCKED**: there is no Windows MT5 terminal and no authorised demo account available to this agent or
to CI. Nothing in this increment is real-tested or production-ready.

## 1. Commits

| Commit | Content |
|---|---|
| `bf6fdc3` | `connectors/mt5.py` rewrite; `connectors/registry.py` (one cached connector per config, shut down on change and at app shutdown); `GET /settings/mt5/health`; `Mt5In` symbol_suffix / stale_after_seconds / timeout_ms; provider-verify and reconcile handle MT5 errors |
| `4d5ddc3` | `tests/fixtures/fake_mt5.py` (FIXTURE), `tests/test_inc07_mt5.py` (18) |
| `13a2ff7` | Settings → MT5 health panel (`features/Mt5Health.tsx`), mapping/suffix/re-validation fields; `frontend/tests/mt5-health.test.tsx` (2) |
| this report commit | report, evidence, KNOWN_ISSUES #37/#59–#60 |

## 2. Capabilities (§9 list)

| Item | Status | Evidence (all with the FIXTURE fake) |
|---|---|---|
| Terminal connect | FIXED | `initialize(login, password, server, timeout[, path])`; init failure → ERROR with `last_error`, link released |
| Login verification | FIXED | `account_info().login` must equal configured login → else `LOGIN_MISMATCH` |
| Server verification | FIXED | `account_info().server` must equal configured server → else `SERVER_MISMATCH` |
| Account information | FIXED | masked login, server, currency, balance, equity, margin, free margin, margin level, leverage, trade mode, company, `as_of` |
| Account currency / leverage / margin / free margin | FIXED | `test_account_specs_positions_orders` |
| Symbol specification (contract size, tick size, tick value, volume min/max/step, digits) | FIXED | labelled `PROVIDER_VERIFIED` with `provider_verified_at` and source `MT5 symbol_info(<broker symbol>) on <server> at <time>`; unknown symbol → None (nothing invented) |
| Open positions | FIXED | ticket, symbol, side, volume, entry, SL, TP, profit, swap, magic |
| Pending orders | FIXED | ticket, symbol, type, volume, price, SL, TP |
| Connection health | FIXED | `health()`: status, validated_at, last_successful_sync, last_error, terminal, masked account, reconnect attempts, next attempt |
| Reconnection | FIXED | after a lost link the next read re-initialises and re-validates; exponential backoff (2^n s, max 300 s) after failures (`test_stale_ping_failure_marks_disconnected_then_backoff`) |
| Disconnect detection | FIXED | None from a read with an IPC error code (-10001…-10005), `terminal_info().connected = False`, or a failed stale ping → DISCONNECTED + shutdown (`test_disconnect_detection_and_terminal_restart_reconnects`) |
| Last successful sync | FIXED | updated on every validated read; persisted in setting `mt5_health`, so it survives a restart (`test_health_endpoint_and_persisted_last_sync`) |
| Error reporting | FIXED | `{code, message, at}` in health, `/settings/connectors`, Settings UI |

## 3. Problems the spec named

| Problem | Status | Fix |
|---|---|---|
| `account_info()` may return None | FIXED | validation fails with `NO_ACCOUNT_INFO`; `account_info()` read raises instead of returning a half object (old code read `None.server` / reported CONNECTED with server "?") |
| CONNECTED without a validated response | FIXED | old `status()` returned CONNECTED after `initialize` even when `account_info()` was None; now terminal connected + account present + login/server match are required (parametrised test, 5 failure modes) |
| Stale status trusted | FIXED | CONNECTED trusted for `stale_after_seconds` (default 30, configurable 5–3600), then re-validated (`test_stale_connected_state_is_revalidated`) |
| Terminal restart | FIXED (FIXTURE) | IPC-lost simulation → DISCONNECTED → new `initialize` on the next read |
| Resources released | FIXED | `shutdown()` (idempotent, context manager); the registry keeps one connector per configuration instead of creating a new never-closed link per request (old behaviour), shuts the old one down on a config change and all at app shutdown |
| Configurable symbol mapping | FIXED | `symbol_map` first, then `symbol_suffix`; editable in Settings |

## 4. No order path

| Check | Status |
|---|---|
| Only read functions used: `READ_FUNCTIONS` = initialize, shutdown, last_error, version, terminal_info, account_info, symbol_info, positions_get, orders_get; every dynamic call goes through `_read`, which asserts membership | PASS |
| AST test: no attribute or string `order_send`, `order_check`, `order_calc_*`, `positions_modify`, `symbol_select`, `market_book_add`; `login()` never called | PASS (`test_module_has_no_order_or_modify_calls_ast_and_text`) |
| Whole-backend grep for `order_send` / `order_check` → no match | PASS (`evidence/inc07/inc07_no_order_calls_grep.txt`) |
| The fake raises on any non-read attribute; recorded calls ⊆ READ_FUNCTIONS | PASS |
| `symbol_select` is not used, so the connector never changes the terminal's Market Watch; a symbol not shown there returns None | PASS (design choice; #60) |
| Live trading remains locked (`LIVE_ADAPTER_NOT_INCLUDED`) | PASS (unchanged) |

## 5. Real demo test

| Item | Status |
|---|---|
| Read-only test against a real MT5 demo terminal/account | **BLOCKED** — no Windows MT5 terminal, no authorised demo login available; CI has neither. Needs the owner to provide a demo account and run on Windows (`pip install MetaTrader5`; the packaged app does not bundle the package). |
| Package behaviour assumptions (IPC error codes, `positions_get()` returning None vs empty tuple, `trade_tick_value` in deposit currency) | NOT TESTED against the real package — taken from the package's public documentation |

## 6. Settings UI

Settings → MT5 shows the health panel (status after validation, read-only badge, last successful sync incl. the
persisted one, last error, masked account, terminal build/connection, reconnect attempts, “Check now”) and the mapping,
suffix and re-validation fields. PASS (component tests en/fa); not exercised against a real terminal.

## 7. Tests and CI

* Local: `tests/test_inc07_mt5.py` 18 passed (`evidence/inc07/inc07_pytest_mt5_fixture.txt`); full backend suite 393
  passed, 49 skipped (`evidence/inc07/full_backend_suite_local_sqlite.txt`).
* CI (workflow_dispatch): see `evidence/inc07/CI_RUNS.md`.

## 8. Remaining

| # | Item | Status |
|---|---|---|
| 37 | Real MT5 terminal / demo account never connected | BLOCKED |
| 59 | MetaTrader5 package is a process-wide singleton: one terminal link per backend process (one MT5 account at a time); multi-account MT5 needs one process per terminal | OPEN |
| 60 | A symbol missing from Market Watch returns None (the connector does not call `symbol_select`, which would change terminal state) | OPEN (by design) |
| — | Broker choice / account country | OWNER DECISION |
