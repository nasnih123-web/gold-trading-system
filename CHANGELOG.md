# Changelog

All notable changes to Gold Trading System. Versions follow [SemVer](https://semver.org/); the Python package spells
pre-releases the PEP 440 way (`1.1.0rc1`) and the MSI uses the numeric form `1.1.0.1` (WiX accepts digits only).

Status words follow the roadmap mission (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED ·
OWNER DECISION. Nothing below was tested on a real user PC, a real GPU, a broker, a market-data provider or an MT5
terminal. **Live trading stays locked** (`LIVE_ADAPTER_NOT_INCLUDED`).

## [1.1.0-rc.1] — unreleased (release candidate on `feature/roadmap-completion`, not tagged)

### Independent review fixes (mission §16; details in `docs/reports/REVIEW_FIXES.md`)
- Tenant isolation: strategy versions are owned through their strategy on `/backtests`, `/backtests/walk-forward` and
  `/signals/scan`; an order's `strategy_id` must be the user's own; foreign IDs answer 404. Systematic tenant test over
  every route that takes a resource ID.
- `ExecutionCoordinator` calls the Live Safety Gate before any non-simulator adapter call; MT5 read guard is an explicit
  raise; cloud production refuses `GTS_REQUIRE_TLS=false`; migration 0012 downgrade refuses (clear message) when
  per-user duplicate idempotency keys exist.
- Equity / P&L / positions derived from DEMO quotes carry `provenance: DEMO` and a DEMO badge in the UI.
- echarts 5.6.0 → 6.1.0 (GHSA-fgmj-fm8m-jvvx fixed); the npm audit gate only honours owner-approved exceptions.
- MSI `1.1.0.1` and the former ECharts exception are no longer described as owner decisions.

Roadmap completion, Increments 0–10. Per-increment details: `docs/reports/`; consolidated status:
`docs/FINAL_ROADMAP_COMPLETION_REPORT.md`.

### Risk engine and paper trading (Increment 1)
- Equity model: ledger balance + unrealized P&L of every open position with its own contract spec and explicit FX; a
  stale, invalid or missing quote gives `UNVERIFIED`, never a made-up equity.
- Persisted drawdown state (high-water mark, daily / weekly / overall limits), halt on breach with time, value and
  reason, owner-only audited resume; survives restart (migration `0006`).
- Per-trade and aggregate risk from stop distance, spread, slippage buffer, commission and expected swap per position.
- Margin, `min_volume` / `max_volume` / `volume_step` checks; volume is never raised automatically; missing data rejects
  the order as `MARGIN_INCOMPLETE` / `MARGIN_UNVERIFIED`.
- Pending orders are re-validated before fill (emergency stop, quote, volume, margin, max positions, risk).
- Account-row locking and unique idempotency keys (SQLite and PostgreSQL); background paper loop.

### Market data (Increment 2)
- Provider registry with health, staleness, back-off, rate limits, failover, provenance labels and a quality score
  (migration `0007`). OANDA, Twelve Data and Navasan adapters are key-gated and stay `NOT_CONFIGURED` (owner decision).
- Iranian unit model (gram, mesghal, mazaneh, coins) kept apart from broker lots; tick → OHLC (M1…W1); chunked
  streaming CSV import; gap reports. All stored times are UTC-aware.

### News and economic calendar (Increment 3)
- News / calendar model (migration `0008`), normalization, gold-relevant categories, impact, dedupe, revisions,
  freshness, alerts, prompt-injection containment. FOMC dates (MANUAL); BLS / BEA / IRNA sources disabled until the
  owner enables them; FMP key-gated. News page with day/week calendar, filters and chart markers.

### Chart and SMC (Increment 4)
- Ten drawing tools persisted per user, account scope, symbol and timeframe (migration `0009`).
- SMC detectors (FVG, order blocks, BOS/CHoCH, swings, equal highs/lows, liquidity sweeps, premium/discount, sessions)
  on closed candles only, with look-ahead and repainting tests. Heuristic analysis, not signals.

### Strategy Builder (Increment 5)
- Typed node-graph flow canvas compiled deterministically (no eval/exec) into `StrategyDefinition`; versioned graphs,
  publish with compiler version and source hash; Pine converter 1.1; MQL5 static analyzer (never converts or runs);
  NL drafts validated by the backend with risk / order fields stripped.

### Forward testing (Increment 6)
- Independent forward-test runs (LIVE from provider ticks, REPLAY from a stored dataset) with hash-chained decisions,
  paper orders through the normal risk engine, restart-safe, separate performance report with low-sample warnings
  (migration `0010`). Exercised on FIXTURE ticks only.

### MT5 read-only (Increment 7)
- Connector rewrite: CONNECTED only after a validated response, login/server checks, stale re-validation, disconnect
  and terminal-restart recovery, link release, configurable symbol mapping. Tested with a FIXTURE fake module only; the
  real demo test is BLOCKED (no terminal / demo account).

### Phase 3 readiness — live stays locked (Increment 8)
- Broker adapter contract, order lifecycle with UNKNOWN, persisted execution coordinator with reconciliation and restart
  recovery, Live Safety Gate (14 checks) and an audited, revocable owner-approval workflow (migration `0011`). Only an
  in-memory simulator exists; the gate reports `LIVE_ADAPTER_NOT_INCLUDED` under every input.

### Cloud and multi-user security (Increment 9)
- Argon2id with rehash-on-login, sessions with expiry / rotation / revocation / device list, TOTP MFA, bounded login
  rate limits, owner token off in cloud mode, TLS enforcement + HSTS, security headers and CSP, log redaction, RBAC
  tests over every route and tenant-isolation tests over every route that takes a resource ID (after review B1), append-only audit triggers, encrypted per-user secret store (migrations
  `0012`, `0013`). Docker / compose / Caddy production stack and backup / restore scripts smoke-tested in CI. Nothing
  deployed.

### Release readiness (Increment 10)
- One version everywhere: `1.1.0-rc.1` (backend, frontend, desktop, Cargo, Tauri; MSI `1.1.0.1`), guarded by
  `backend/tests/test_inc10_release.py`. Settings → About shows "—" instead of a hard-coded version when the backend is
  unreachable.
- Hash-locked Python dependencies (`backend/requirements.lock`, `pip install --require-hashes`) for CI and the sidecar.
- Dependency gates: `pip-audit` on the lock, `npm audit` (production) gate with dated, reasoned exceptions
  (`scripts/release/npm-audit-exceptions.json`), CycloneDX SBOMs (Python, npm, Rust), license inventories
  (`scripts/release/licenses.py`). npm override pins the patched MCP server SDK (`^2.3.0`) pulled in by the glass
  renderer.
- Upgrade test from a real v1.0.0 database (`0005` → head) on SQLite and PostgreSQL; installer upgrade (v1.0.0 setup.exe
  → RC), installed version check and uninstall test on the Windows runner.

### Database
- New Alembic revisions `0006`–`0013`. A v1.0.0 database upgrades in place on first start (tested from real v1.0.0
  fixtures). Back up `%APPDATA%\dev.goldtradingsystem.desktop\gts.db` before upgrading.

### Known limits
- See `KNOWN_ISSUES.md`. No market-data, news or AI provider is configured; no broker adapter; installers unsigned; no
  project license chosen; GPU / Liquid Glass and real-PC behaviour NOT TESTED.

## [1.0.0] — 2026-12-22 (pre-release, tag `v1.0.0`, commit `6972943`)
- First installable Windows build (NSIS, MSI, portable ZIP); paper trading only. See the v1.0.0 GitHub pre-release.
