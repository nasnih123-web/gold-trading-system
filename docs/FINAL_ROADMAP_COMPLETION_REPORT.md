# Final roadmap completion report — Gold Trading System (Increments 0–10)

Date 2026-12-23 · Branch [`feature/roadmap-completion`](https://github.com/nasnih123-web/gold-trading-system/tree/feature/roadmap-completion)
· Pull request: [#1](https://github.com/nasnih123-web/gold-trading-system/pull/1) (draft, owner review required, **not merged**) · Release candidate **1.1.0-rc.1** (no tag, no release)

**Independent review (§16):** done on head `51de2ef` — verdict CHANGES REQUESTED (B1 cross-tenant strategy-version access, B2 owner decisions recorded without approval, 9 non-blocking findings). Every finding, its fix commit and status: [`docs/reports/REVIEW_FIXES.md`](reports/REVIEW_FIXES.md). The sections below are updated for those fixes.

Status vocabulary (mission §14): **PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION**.

## 0. Honest summary

- All eleven increments (0–10) were implemented on the feature branch in 58 small commits before the report commits, each pushed on its
  own after a gitleaks scan; `main` was never touched, nothing was merged, tagged or released.
- CI on the review-fix code head `0907087` (workflow_dispatch [51195492558](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51195492558); the run on the final report head is linked in the PR): backend (SQLite **464 passed, 52 skipped**, PostgreSQL 17 **52 passed**, Alembic
  up/check/down/up, backup/restore, pip-audit "No known vulnerabilities found"), frontend (**88 passed (15 files)**, build, npm audit gate "0 advisories, 0 not accepted" — no exception), deploy stack
  smoke test, and Windows (backend tests, sidecar, `cargo test` 3 passed, `tauri build` NSIS + MSI + ZIP, install,
  upgrade from the published v1.0.0 installer, WebView2 smoke test, uninstall).
- **Live trading stays locked.** No broker adapter exists; the Live Safety Gate reports `LIVE_ADAPTER_NOT_INCLUDED`
  under every input. No real or demo order was sent, no broker account was touched.
- **Nothing was tested on real hardware or real external services:** no real user PC, no GPU (Liquid Glass / WebGPU),
  no broker, no market-data / news / AI provider, no MT5 terminal. Every provider stays `NOT_CONFIGURED` until the owner
  chooses one. Windows behaviour is verified on the GitHub Actions runner only (CI-VERIFIED). Simulators, fake modules
  and FIXTURE data are labelled as such and are not presented as real connections.
- The independent read-only review required by mission §16 was done (CHANGES REQUESTED) and its findings were fixed
  ([REVIEW_FIXES](reports/REVIEW_FIXES.md)); merge still needs the owner's review and approval.

## 1. Baseline

| Item | Value |
|---|---|
| Repository | https://github.com/nasnih123-web/gold-trading-system |
| Baseline commit (`main`, unchanged at the end) | `6972943a69d57d0590a511cae0ab3428077cff94` (tag `v1.0.0`, CI 50940228750 / 50940246825 green) |
| Baseline tests | backend 232 passed / 13 skipped (SQLite), 13 on PostgreSQL; frontend 52; Rust 3 |
| Final head | `feature/roadmap-completion` HEAD. Reviewed head `51de2ef` (CI [51185034107](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51185034107) dispatch, [51185049870](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51185049870) pull_request, both green). Review fixes: code/evidence last changed in `0907087` (CI [51195492558](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51195492558)); later commits are report-only |
| Diff vs `main` | 289 files changed, 44977 insertions(+), 627 deletions(-) (before the report commit) |

## 2. Status of each phase

| Increment / phase (spec §) | Status | Headline | Report |
|---|---|---|---|
| 0 Baseline audit | PASS | Baseline reproduced; 19 risk-engine findings (R1–R19) | [BASELINE_AUDIT](reports/BASELINE_AUDIT.md) |
| 1 Risk engine & paper (§3) | FIXED / CI-VERIFIED | Equity, drawdown + HWM + halt/resume, per-position risk, margin, volume, pending re-validation, concurrency/idempotency on SQLite + PostgreSQL. Swap accrual on paper positions OPEN (#41) | [INCREMENT_01](reports/INCREMENT_01_RISK_ENGINE.md) |
| 2 Market data (§4) | PARTIAL | Architecture, adapters, Iranian units, time series done and tested on FIXTURE HTTP; **no provider connected** (OWNER DECISION) | [INCREMENT_02](reports/INCREMENT_02_MARKET_DATA.md) |
| 3 News & calendar (§5) | PARTIAL | Model, parsers, UI, prompt-injection containment; FOMC dates (MANUAL) only by default; no consensus forecasts without a paid vendor (OWNER DECISION) | [INCREMENT_03](reports/INCREMENT_03_NEWS.md) |
| 4 Chart & SMC (§6) | FIXED / NOT TESTED (real data) | 10 persisted drawing tools; 8 SMC detectors on closed candles with look-ahead / repainting tests; no real dataset with provenance | [INCREMENT_04](reports/INCREMENT_04_CHART_SMC.md) |
| 5 Strategy builder (§7) | FIXED / PARTIAL | Typed node graph + deterministic compiler (no eval/exec), Pine 1.1, MQL5 static analysis, NL drafts; nesting limited by the rule schema (#49) | [INCREMENT_05](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 6 Forward testing (§8) | FIXED / BLOCKED (live data) | LIVE + REPLAY runs, hash-chained decisions, restart-safe, separate report; LIVE exercised on FIXTURE ticks only | [INCREMENT_06](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 7 MT5 (§9) | FIXED (fake) / BLOCKED (real demo) | Connector rewrite tested against a FIXTURE fake module; real read-only demo test BLOCKED (no terminal / demo account) | [INCREMENT_07](reports/INCREMENT_07_MT5.md) |
| 8 Phase-3 readiness (§10) | PASS (simulator) / BLOCKED (broker) | Adapter contract, lifecycle with UNKNOWN, coordinator, reconciliation, Live Safety Gate, owner approval; live LOCKED | [INCREMENT_08](reports/INCREMENT_08_LIVE_READINESS.md) |
| 9 Cloud & multi-user (§11) | FIXED / CI-VERIFIED / OWNER DECISION (hosting) | Argon2id, sessions, MFA, rate limits, cloud rules, headers/CSP, RBAC tests over every route, tenant tests over every route taking a resource ID (after review B1), audit triggers, secret store, prod stack smoke test; nothing deployed | [INCREMENT_09](reports/INCREMENT_09_CLOUD.md) |
| 10 Release readiness (§12) | CI-VERIFIED / NOT TESTED (GPU, real PC) / OWNER DECISION (signing, license) | Version 1.1.0-rc.1, hash locks, audits, SBOMs, installer upgrade/uninstall tests, docs, this report, draft PR | [INCREMENT_10](reports/INCREMENT_10_RELEASE.md) |

Every individual roadmap item with its status and evidence is listed in **Appendix A** (generated from the
increment reports).

## 3. Tests

| Suite | Baseline (v1.0.0) | Final | Where |
|---|---|---|---|
| Backend pytest, SQLite | 232 passed, 13 skipped | **464 passed, 52 skipped**, 0 failed (446 / 52 on the reviewed head) | CI 51195492558 (Linux + Windows), local sandbox |
| Backend pytest, PostgreSQL 17 (`-m postgres`) | 13 passed | **52 passed**, 0 failed | CI 51195492558 |
| Alembic upgrade / check / downgrade / upgrade (PostgreSQL 17) | PASS | PASS | CI |
| Upgrade of a real v1.0.0 database (0005 → 0013) | — | PASS SQLite + PostgreSQL; plus installer upgrade on Windows | `test_inc10_upgrade_v100.py`, CI windows |
| ruff / mypy | PASS (81 files) | PASS (123 files) | CI + local |
| Frontend vitest | 52 | **88 passed (15 files)** (85 on the reviewed head) | CI |
| Frontend typecheck / ESLint / build / Playwright screenshots | PASS | PASS | CI |
| Rust `cargo test --locked` | 3 | **3 passed** | CI windows |
| Skipped tests | 13 | 52 — all are the PostgreSQL-only tests, which run (and pass) in the PostgreSQL step | — |
| Failed tests | 0 | 0 on the final head | — |

Test growth per increment (backend SQLite): Inc 1 253/27 · Inc 2 274/30 · Inc 3 288/32 · Inc 4–5 361/40 · Inc 6–7 393/49 ·
Inc 8–9 441/51 · Inc 10 446/52 · review fixes 464/52.

## 4. Errors and regressions found during the mission

| Found | What | Status |
|---|---|---|
| Inc 0 | 19 risk-engine defects R1–R19 (equity = balance, aggregate risk with the new order's spec, `maximum_drawdown` not enforced, no max-volume / margin, pending fills unchecked, idempotency races, …) | FIXED in Inc 1 (R19 in Inc 9) |
| Inc 3 | Windows CI decoded a Persian UTF-8 fixture as cp1252 (run 50999713895 failed) | FIXED (`de96413`, run 51000306220 green) |
| Inc 7 | MT5 reported CONNECTED when `account_info()` returned None; terminal link leaked | FIXED |
| Inc 9 | XSS in the code highlighter tokenizer | FIXED (`0b0bd51`) |
| Inc 9 | CI deploy job: cloud mode correctly refused a loopback CORS origin (run 51024954624 failed, then cancelled) | FIXED (`eea1680`, run 51025565460 green) |
| Inc 10 | npm advisories: MCP server SDK (via the glass renderer) and ECharts Lines tooltip | MCP: FIXED by override (#75). ECharts: first covered by an exception wrongly recorded as owner-accepted (review B2); now FIXED by echarts 6.1.0, no exception (#74) |
| Inc 10 | First installer-upgrade run carried only a CI marker row because v1.0.0 had not created its owner yet | FIXED: test now seeds the real v1.0.0 fixture DB (`d0733f7`) |
| Review | B1: `/backtests`, `/backtests/walk-forward`, `/signals/scan` used another user's strategy version; order `strategy_id` unchecked | FIXED (`014f5fb`, systematic test `599ade0`) |
| Review | N1 coordinator without Live Safety Gate · N2 MT5 `assert` guard · N3 TLS off in cloud production · N4 unsafe 0012 downgrade · N6 empty pip-audit evidence · N7 DEMO-derived equity not flagged | FIXED ([REVIEW_FIXES](reports/REVIEW_FIXES.md)) |
| — | No regression of v1.0.0 behaviour found: every pre-existing test still passes | PASS |

## 5. Open issues (not fixed)

From `KNOWN_ISSUES.md` (full list there): no provider connected (#35, #44–#47, #54); swap accrual on paper positions
(#41); chunked upload not in the UI (#48); rule-schema nesting (#49); SMC on real data (#50); fixed-UTC sessions (#51);
chart drag (#52); forward-test limits (#55–#58); MT5 single account per process (#59); no broker adapter (#61–#64);
auth extras (MFA recovery codes, e-mail reset, WebAuthn, #65); no organisation model (#66); monitoring (#67);
deployment (#68–#69); fixed-window rate limit (#70); audit trigger note (#71); MSI version (OWNER DECISION) and MSI upgrade untested (#73); upstream MCP dependency (#75); RustSec audit not run (#77); English-only backend messages (#16);
`freezePrototype` off (#33); admin scope across users (#81); evidence size (#82).

## 6. Not tested (and why)

| Item | Why |
|---|---|
| Real user PC (Windows 10/11 install, SmartScreen, WebView2 bootstrap, long session) | Only the GitHub `windows-latest` runner was available |
| GPU: WebGPU adapter, Liquid Glass rendering, GPU memory, CPU, error recovery | Runner has no GPU; the CSS fallback is **not** counted as WebGPU evidence |
| Market-data, news and AI providers (OANDA, Twelve Data, Navasan, FMP, BLS/BEA/IRNA live, OpenRouter/Groq) | No owner choice / no keys; adapters tested on FIXTURE responses |
| MT5 terminal and demo account | None available; FIXTURE fake module only |
| Broker / demo order routing | No broker chosen; in-memory simulator only |
| Telegram with a real bot | No owner bot token |
| MSI install / upgrade; interactive uninstall | CI installs the NSIS build silently only |
| Public cloud deployment, Let's Encrypt, load / soak, off-site backups, PITR | Hosting is an owner decision; stack smoke-tested in CI only |
| Third-party penetration test | Not in scope of an automated agent |

## 7. Security status

PASS / CI-VERIFIED: Argon2id + rehash, session expiry / rotation / revocation, TOTP MFA, bounded login rate limits
(memory or DB), owner token disabled in cloud mode, env secrets local-only, TLS enforcement + HSTS, CSP and security
headers, CORS allowlist validation (and TLS cannot be turned off in cloud production), append-only audit (ORM guard +
DB triggers), log redaction, authentication and viewer-RBAC tests over every route, tenant-isolation tests over every
route that takes a resource ID (coverage enforced by route enumeration; added after review finding B1, which found
cross-tenant strategy-version access on three routes, now fixed), encrypted per-user secret store, prompt-injection containment for news / AI, no
eval/exec in the strategy compiler, MQL5/Pine never executed, live lock with no environment bypass, gitleaks before
every push (one documented false positive: the public RFC 6238 test seed, `.gitleaksignore`), pip-audit clean, npm
audit gate clean with no exception (echarts 6.1.0; exceptions only count with the owner's recorded approval), Live
Safety Gate enforced inside the execution coordinator. OPEN: MFA recovery codes / e-mail reset / WebAuthn (#65), RustSec (#77),
admin scope across users (#81), external pen test. Details: `docs/SECURITY.md`, `docs/reports/INCREMENT_09_CLOUD.md`.

## 8. Release status

`1.1.0-rc.1` release candidate (MSI ProductVersion `1.1.0.1` — the agent's proposal, **OWNER DECISION pending**, #73). Installers are CI artifacts
(retained 90 days; the table below is run 51181928191, later runs such as 51195492558 rebuild them with other hashes), **unsigned**, **not tagged, not released**. SBOMs (CycloneDX) and license inventories for Python,
npm and Rust are CI artifacts. Release notes EN + FA, CHANGELOG, migration notes, install, backup/restore and security
docs are in the repo.

Release-candidate installers of CI run [51181928191](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51181928191) (`d0733f7`), from its `SHA256SUMS.txt`:

| File | Bytes | SHA-256 |
|---|---|---|
| `Gold Trading System_1.1.0-rc.1_x64-setup.exe` | 40,633,570 | `fb2e715ba07f8c113430624528ad62cb444c27c7190659e453298df5aff5a84f` |
| `Gold Trading System_1.1.0-rc.1_x64_en-US.msi` | 50,463,828 | `9634b0006f68cdcaa9cc22849e542a48520de58c42c54f1739a33f7bfa4a23c7` |
| `GoldTradingSystem_1.1.0-rc.1_x64_portable.zip` | 49,149,593 | `a9c41d4ff3772dcda8e2af297ae5b09275b9dc3a7ac2979957da99604d5ee4da` |

Builds are not byte-reproducible between CI runs (timestamps), so a later run's artifacts have other hashes; always check against the `SHA256SUMS.txt` shipped with the artifact you download.

## 9. Database changes

New Alembic revisions on top of v1.0.0's `0005_v1_trading_core` (all with downgrade; up/check/down/up verified on
PostgreSQL 17 in CI; real v1.0.0 databases upgrade in place):

| Revision | Content |
|---|---|
| `0006_risk_engine` | new `account_risk_states` (HWM, period starts, halt); `risk_configurations` + daily/weekly drawdown, require SL, slippage buffer, holding nights, quote max age; `contract_specs` swap fields; `trading_accounts.lock_version` (row lock) |
| `0007_market_data` | `market_provider_states`, `provider_ticks`, `dataset_uploads`, `dataset_upload_chunks` |
| `0008_news` | `economic_events` (with revisions), `news_items` |
| `0009_chart_builder` | `chart_drawings`, `strategy_graphs`; `strategy_versions` + compiler version / source hash / origin |
| `0010_forward_testing` | `forward_runs`, `forward_decisions`, `forward_trades` |
| `0011_live_readiness` | `broker_orders`, `live_approvals` |
| `0012_cloud_security` | `auth_rate_limits`; `users` + password_changed_at / TOTP columns; `user_sessions` + last_seen / ip / user agent / revoke reason / mfa; `orders.user_id` (backfilled) + unique (user_id, idempotency_key); audit_logs append-only triggers |
| `0013_user_secrets` | encrypted per-user secret store |

## 10. Owner decisions (consolidated — all pending; none is recorded as made by the owner)

| # | Decision | Options / research | Current default in code |
|---|---|---|---|
| 1 | **Broker and country of account** | `docs/research/BROKER_OPTIONS.md` | none; live locked, `LIVE_ADAPTER_NOT_INCLUDED` |
| 2 | **Global gold data provider** (XAUUSD, XAGUSD) | `docs/research/MARKET_DATA_PROVIDERS.md` (OANDA, Twelve Data, …) | adapters `NOT_CONFIGURED`, no requests |
| 3 | **Iranian market data provider** | same file; note BrsApi stopped gold/FX APIs and TGJU terms forbid copying prices without written agreement | Navasan adapter `NOT_CONFIGURED`; Toman→IRR assumption (#45) |
| 4 | **News / economic calendar provider** and consensus forecasts | `docs/research/NEWS_CALENDAR_PROVIDERS.md` | FOMC dates (MANUAL); BLS/BEA/IRNA off; FMP key-gated |
| 5 | **AI provider key** (NL builder, news brief) | OpenRouter / Groq gateway | none configured |
| 6 | **DXY source** | no default mapping (#45) | not shown |
| 7 | **Risk policy values** (max / daily / weekly drawdown, risk per trade, aggregate, max positions, leverage, require SL, slippage buffer) | Risk page | empty until set |
| 8 | **Drawdown period boundary** (UTC vs broker server time vs Tehran) | #42 | UTC day, ISO week (UTC) |
| 9 | **Maximum quote age** | #42 | 300 s |
| 10 | **Swap rollover time** and nightly accrual on paper positions | #41 | not posted (forward tests book swap) |
| 11 | **Session windows with DST** (exchange-local) | #51 | fixed UTC windows |
| 12 | **MT5 demo account / terminal** for the read-only real test | Inc 7 report | BLOCKED until provided |
| 13 | **Code signing** | `docs/research/CODE_SIGNING_OPTIONS.md` (several CAs refuse Iran; Azure Artifact Signing individuals US/CA only) | unsigned |
| 14 | **Project license** incl. third-party notice naming **psycopg / psycopg-binary (LGPL-3.0-only)** shipped in the sidecar | `docs/research/LICENSE_OPTIONS.md`; inventories in CI artifacts | no LICENSE file (all rights reserved) |
| 15 | **Cloud host, domain, backup policy** (off-site, PITR) | `docs/research/CLOUD_HOSTING_OPTIONS.md`, `docs/DEPLOYMENT.md` | nothing deployed |
| 16 | **Organisation / multi-customer model** | #66 | tenant = user; admin is global |
| 17 | **MSI version scheme** | #73 | **OWNER DECISION (pending).** Built as `1.1.0.1` for 1.1.0-rc.1 (proposal; Windows Installer needs digits); a final release needs MSI > 1.1.0.1. An earlier version of this report wrongly said the owner had accepted it (review B2) |
| 18 | ~~ECharts advisory exception~~ | #74 | **No decision needed:** echarts upgraded to 6.1.0 (fixed), exception removed. An earlier version of this report wrongly said the owner had accepted an exception (review B2) |
| 19 | Light-theme colour adjustments for WCAG AA | #3 | darkened values in use |
| 20 | Tag / GitHub release of 1.1.0, merge of the PR | independent review done, findings fixed (REVIEW_FIXES) | none |

## 11. CI runs (workflow_dispatch on `feature/roadmap-completion` unless noted)

| Run | Head | Scope | Result |
|---|---|---|---|
| [50940228750](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50940228750) / [50940246825](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50940246825) | `6972943` (`main` / tag `v1.0.0`, push) | baseline | green |
| [50991761980](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50991761980) | `ca2edac` | Inc 1 | green |
| [50993132053](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50993132053) | `19c0277` | Inc 1 final | green |
| [50998009054](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50998009054) | `8f3e28a` | Inc 2 | green |
| [50999713895](https://github.com/nasnih123-web/gold-trading-system/actions/runs/50999713895) | `3437da8` | Inc 3 | **failed** (Windows read a UTF-8 fixture as cp1252) → fixed |
| [51000306220](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51000306220) | `de96413` | Inc 3 fix | green |
| [51001876044](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51001876044) | `eb2a8e8` | Inc 3 reports | green |
| [51007134025](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51007134025) | `7fef221` | Inc 4 + 5 | green |
| [51013218078](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51013218078) | `6ae79cd` | Inc 6 | green |
| [51015080387](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51015080387) | `36d8013` | Inc 7 | green |
| [51020496231](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51020496231) | `df7743a` | Inc 8 | green |
| [51024954624](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51024954624) | `f645ac4` | Inc 9, first `deploy` job | **failed** (cloud mode refused loopback CORS origin), cancelled → fixed |
| [51025565460](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51025565460) | `eea1680` | Inc 9 | green (incl. deploy) |
| [51179067937](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51179067937) | `20d1db4` | Inc 10 CI additions | green (upgrade test too weak, strengthened) |
| [51181928191](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51181928191) | `d0733f7` | Inc 10, seeded upgrade test | **green: backend, frontend, deploy, windows** |
| [51185034107](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51185034107) / [51185049870](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51185049870) | `51de2ef` (dispatch / pull_request) | reviewed head | green: backend, frontend, deploy, windows (release skipped: tags only) |
| [51195492558](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51195492558) | `0907087` | review fixes (code + evidence) | green: backend, frontend, deploy, windows |
| [51195491556](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51195491556) | `0907087` (pull_request) | review fixes | backend, frontend green; windows green; deploy failed on a runner port clash (`0.0.0.0:443 already in use`, infrastructure) — same commit's dispatch deploy is green |
| final head | — | run on the final report head (workflow_dispatch) and its `pull_request` run | linked in the PR description |

The workflow triggers on `pull_request` as well; the mission spec does not require manual-only CI, so opening the draft PR starts a run automatically and the trigger was left as is.

## 12. Evidence (SHA-256)

| Evidence folder | Files | SHA-256 of its `SHA256SUMS.txt` |
|---|---|---|
| `docs/reports/evidence/inc00/` | 9 | `df74965dcd273acc4fce026d7a30cce6d1c07729530895d6a6451e65b613355f` |
| `docs/reports/evidence/inc01/` | 12 | `cf1ce8528d4e1a48a9111933403186e26bf3c02b48c8a866621a7efe07a7cefb` |
| `docs/reports/evidence/inc02/` | 3 | `b2c843d8e649e1bf21bcc32c0dadccf12f3b85719b330ee0dcf5810767fc88b6` |
| `docs/reports/evidence/inc03/` | 12 | `0fb376dcf40bb5ec5b330e9140bed3b3d406cad8a4c4d957afb2b0204984609c` |
| `docs/reports/evidence/inc04/` | 7 | `1bb394c088476fe8da5cab85fac2824efbd65e1ce90c873b744889d8f745063d` |
| `docs/reports/evidence/inc05/` | 5 | `6c9d1c3f8484c12c04ffbc04093029e778472f04caa6adfef64f4f92e435bdea` |
| `docs/reports/evidence/inc06/` | 3 | `b9a896d82bbd10a35ac60268687ff39a7b5a393e6f6285b9939f0381ec5895c9` |
| `docs/reports/evidence/inc07/` | 5 | `fbaf7aab2af7b20546a28e87ed02c11defd126cc2ae7171f599a0bca276f7cdf` |
| `docs/reports/evidence/inc08/` | 4 | `e4a233ece6e7b9dee012a377e44ef2645181fb58bb37a9f91450c5487b53e2cb` |
| `docs/reports/evidence/inc09/` | 5 | `5904dc5ede0e4dfd3970d1967d0ec4b38f7c6a1a68ae8c6a888c2e40afbd0588` |
| `docs/reports/evidence/inc10/` | 14 | `f6292d6fb298b5dc1973ff22c3e386f936a2ed0aa501c302ce1bf149c8af79df` |

The `inc10` copy of run 51181928191's `pip-audit.txt` was an empty file (0 bytes, review N6); it was removed and
replaced by `pip_audit_ci_run51185049870.txt`, the verbatim verdict of the reviewed-head run ("No known vulnerabilities
found"). `npm_audit_gate_local.txt` records the gate as it was before the review (1 advisory under the since-removed
exception); the current gate output is in the CI logs (frontend job: "0 advisories, 0 not accepted").

Each folder's `SHA256SUMS.txt` lists the SHA-256 of every evidence file in it (`sha256sum -c SHA256SUMS.txt`). Older v1.0 evidence: `docs/evidence/SHA256SUMS.txt`. Increment 10 files:

```
9561f06cac21d7228f339455cad5f9c6b3b56a62b4192c567669c54b60cd3551  CI_RUNS.md
88a61b92687d6ae1685c00f80abffb6e378dd65f4de386d3a42c4eaaf4506a46  ci_51181928191_backend.txt
6e72f0cda5c78018c22e63ffb1b472b7610ac6d6c1f006813bb292279bbb195b  ci_51181928191_deploy.txt
b1f1e780870c3d5bf144edb47b9dcbcd2bf2a6a52940df68c2c11e26e35f5fbc  ci_51181928191_frontend.txt
948f2a84831a1d708d7ce11877833f8cc830f807cbef5c2d6aabbe12a7af865f  ci_51181928191_windows.txt
95fd6c55c2167e1509d6109d5e6a49f2c8e39357e173eaf60f428931c105c572  full_backend_suite_local_sqlite.txt
3f2fa1086be402c8c65458649dffa111689c32a8b34f0c945b86c2e33ef48437  licenses-npm-local.md
3c027539de0ec44f8e58020a5cf42e8c2944dfceb6cedfae0dc59b65e913950b  licenses-python-local.md
6e2b3d3294892243ebfc8841368c77f278252070abc62562490a9fb270930d35  npm_audit_gate_local.txt
f8a16d8e5006e7003626db4d4224ece59f22161d2dc61cf3490abf3b3a2122eb  pip_audit_ci_run51185049870.txt
15950a68a7ed99c59779717acefdceb3f69cfd31bde67d2c954f2a3cea4d7955  pip_audit_local.txt
3dd1af78df147aa372328c3139bf5779d4ff73b5ab2173250b83210fdf0304b4  ruff_mypy_local.txt
3a244cac2c36425c880ade16864a35bb88cfaf78668cfdb3113c8de4d21093a2  sbom_run51181928191/backend/licenses-python.md
bb3c51ba09ce12ec4a29c72aebe4acb1624bc9ed534830d0e1fb05446bec195d  sbom_run51181928191/backend/sbom-python.cdx.json
d588a0d87ff2871b2d5293bfd1a1f824d5086c952f1a14ead55d42ebfac56ca3  sbom_run51181928191/frontend/licenses-npm.md
b5f9785f8f0dbb7c85c3c59c9e6a96128da2b7e0f9875c73733d6a533be9c507  sbom_run51181928191/frontend/sbom-npm.cdx.json
4d25fe6262a5acc2421eb68af0acb141981224f773a1bf10834fd07d618953d5  sbom_run51181928191/windows/licenses-rust.md
d98d57a2c8cc343f476bfb89bb017e817ab5cec65573269e36b6383fb0631c00  sbom_run51181928191/windows/sbom-rust.cdx.json
```

## 13. Commits created (oldest first)

| # | Commit | Subject |
|---|---|---|
| 1 | [`9d8764b`](https://github.com/nasnih123-web/gold-trading-system/commit/9d8764b) | Increment 0: baseline audit report and test evidence (commit 6972943) |
| 2 | [`029468f`](https://github.com/nasnih123-web/gold-trading-system/commit/029468f) | Risk engine: unified equity model, persisted drawdown/high-water mark with halt+resume, per-position spec/FX risk, margin and max-volume checks, pending revalidation, race-safe ide… |
| 3 | [`818c1f0`](https://github.com/nasnih123-web/gold-trading-system/commit/818c1f0) | Paper engine loop in the backend (pending orders and SL/TP no longer depend on a page polling); lock keeps updated_at |
| 4 | [`ca2edac`](https://github.com/nasnih123-web/gold-trading-system/commit/ca2edac) | Tests: risk engine section 3.8 (equity, drawdown/HWM/restart, per-trade and aggregate risk, FX, margin, volume, pending revalidation, concurrency on SQLite+PostgreSQL, migration 00… |
| 5 | [`01923a3`](https://github.com/nasnih123-web/gold-trading-system/commit/01923a3) | Size calculator: margin converts the instrument quote currency with an explicit FX rate (no tick-currency assumption); regression test |
| 6 | [`312d8ef`](https://github.com/nasnih123-web/gold-trading-system/commit/312d8ef) | Risk page: drawdown/halt panel with owner resume, drawdown-period/cost/freshness/stop-loss policy fields; swap fields on contract specs; equity/margin shown as UNVERIFIED instead o… |
| 7 | [`19c0277`](https://github.com/nasnih123-web/gold-trading-system/commit/19c0277) | Increment 1 report, evidence (test output, SHA-256), KNOWN_ISSUES #40-#43 |
| 8 | [`c123247`](https://github.com/nasnih123-web/gold-trading-system/commit/c123247) | Increment 1: record green CI runs (backend incl. PostgreSQL, frontend, windows) |
| 9 | [`66030db`](https://github.com/nasnih123-web/gold-trading-system/commit/66030db) | Docs: provider/option research (market data, news/calendar, license, code signing, cloud hosting, broker) for owner decisions |
| 10 | [`ac276ca`](https://github.com/nasnih123-web/gold-trading-system/commit/ac276ca) | Market data: provider registry (health, staleness, back-off, rate limits, failover), provenance + quality score, key-gated OANDA/Twelve Data/Navasan adapters (NOT_CONFIGURED withou… |
| 11 | [`a972d70`](https://github.com/nasnih123-web/gold-trading-system/commit/a972d70) | Market data: Iranian unit model (gram/mesghal/coins, purity, explicit conversions, not LOTs), tick->OHLC M1..W1 with incomplete-bar flag and gaps, chunked/streaming CSV import (#29… |
| 12 | [`8f3e28a`](https://github.com/nasnih123-web/gold-trading-system/commit/8f3e28a) | Markets/Chart: provider status card (health, missing config, last update, back-off), provenance/age/quality per quote, null-safe last-only quotes, Iranian units converter; componen… |
| 13 | [`de56c3f`](https://github.com/nasnih123-web/gold-trading-system/commit/de56c3f) | News + economic calendar: normalized items/events (migration 0008), categories, impact heuristic, dedupe (canonical URL + near-duplicate titles), freshness (old news never new), re… |
| 14 | [`3437da8`](https://github.com/nasnih123-web/gold-trading-system/commit/3437da8) | News page: daily/weekly economic calendar with impact/currency/country filters, actual/forecast/previous/revision, headlines with source, trust, publication + ingest time and fresh… |
| 15 | [`de96413`](https://github.com/nasnih123-web/gold-trading-system/commit/de96413) | Tests: read news fixtures as UTF-8 (Windows runner decoded the Persian RSS fixture with cp1252) |
| 16 | [`eb2a8e8`](https://github.com/nasnih123-web/gold-trading-system/commit/eb2a8e8) | Increment 2 + 3 reports, evidence (test output, CI runs, SHA-256), KNOWN_ISSUES #29/#35 updated, #44-#48 added |
| 17 | [`454f770`](https://github.com/nasnih123-web/gold-trading-system/commit/454f770) | SMC detectors (heuristic, closed candles only): swings, HH/HL/LH/LL, BOS/CHoCH, FVG with fill/mitigation, order blocks with invalidation, equal highs/lows, liquidity sweeps, premiu… |
| 18 | [`168a5b2`](https://github.com/nasnih123-web/gold-trading-system/commit/168a5b2) | Chart drawings API (10 kinds, per user/account/symbol/timeframe, style, visibility, optimistic revision) + SMC overlay endpoint; migration 0009 (chart_drawings, strategy_graphs, st… |
| 19 | [`ec723a8`](https://github.com/nasnih123-web/gold-trading-system/commit/ec723a8) | Strategy Builder backend: deterministic graph compiler (schema/type/cycle/rule/indicator/risk validation, compiler version + graph hash), versioned graph save/load/publish, Pine co… |
| 20 | [`5e6c477`](https://github.com/nasnih123-web/gold-trading-system/commit/5e6c477) | Chart page: drawing toolbar (10 tools) with click-to-place, move, colour/width/dash, show/hide, label/price edit and delete, persisted per symbol/timeframe/account; SMC overlay tog… |
| 21 | [`7fef221`](https://github.com/nasnih123-web/gold-trading-system/commit/7fef221) | Builder: real flow canvas (typed ports, add/remove/connect, cycle + type checks, params editor, backend compile with node-level errors, versioned save/load, publish); MQL5 analyzer… |
| 22 | [`c3b78ce`](https://github.com/nasnih123-web/gold-trading-system/commit/c3b78ce) | Increment 4 + 5 reports, SMC algorithm definitions, evidence (test output, CI run, SHA-256), KNOWN_ISSUES #8/#36 updated, #49-#53 added |
| 23 | [`5bd90f0`](https://github.com/nasnih123-web/gold-trading-system/commit/5bd90f0) | Risk engine: replay quote context (REPLAY-labelled, one sandboxed account + symbol, replay clock) for forward-test replay; place_order can require the fill quote's provenance; repl… |
| 24 | [`192cd68`](https://github.com/nasnih123-web/gold-trading-system/commit/192cd68) | Forward testing schema: forward_runs (immutable definition/config hashes, cursor, state), forward_decisions (one per run+bar, hash-chained), forward_trades; migration 0010 |
| 25 | [`2c3d7db`](https://github.com/nasnih123-web/gold-trading-system/commit/2c3d7db) | Forward testing engine + API: LIVE (closed provider-tick bars, same-provenance fresh fills, no late trades) and REPLAY (dataset, next-open fills, backtest SL/TP rules); paper order… |
| 26 | [`14d1191`](https://github.com/nasnih123-web/gold-trading-system/commit/14d1191) | Tests: forward metrics vs hand-computed example, replay = backtest trades, no look-ahead (truncated dataset), restart/stop-start, crash between order and trade record, duplicate ba… |
| 27 | [`6ae79cd`](https://github.com/nasnih123-web/gold-trading-system/commit/6ae79cd) | Frontend: Forward Testing page (fa/en) - create LIVE/REPLAY runs, start/stop/process, report with metrics, low-sample warnings, trades, hash traceability, chain status, side-by-sid… |
| 28 | [`bf6fdc3`](https://github.com/nasnih123-web/gold-trading-system/commit/bf6fdc3) | MT5 read-only connector hardening: CONNECTED only after validated response (terminal connected, account_info not None, login + server match), stale state re-validated, disconnect/t… |
| 29 | [`4d5ddc3`](https://github.com/nasnih123-web/gold-trading-system/commit/4d5ddc3) | Tests: MT5 connector against a FIXTURE fake MetaTrader5 module - AST/grep proof of no order calls, validation failures (None account_info, login/server mismatch, terminal offline, … |
| 30 | [`13a2ff7`](https://github.com/nasnih123-web/gold-trading-system/commit/13a2ff7) | Settings > MT5: health panel (status after validation, read-only badge, last successful sync incl. persisted, last error, masked account, terminal, reconnect attempts, check now), … |
| 31 | [`36d8013`](https://github.com/nasnih123-web/gold-trading-system/commit/36d8013) | Increment 6 + 7 reports (per-item status), evidence (test output, no-order-calls grep), KNOWN_ISSUES #37/#41 updated, #54-#60 added; forward swap comment points to #41 |
| 32 | [`3b47ba9`](https://github.com/nasnih123-web/gold-trading-system/commit/3b47ba9) | Evidence: CI runs for Increments 6 + 7 (backend SQLite+PostgreSQL, frontend, windows all green) and SHA-256 sums |
| 33 | [`59b9387`](https://github.com/nasnih123-web/gold-trading-system/commit/59b9387) | Increment 8: broker adapter contract, order lifecycle state machine (incl. UNKNOWN), DB-persisted execution coordinator with reconciliation/recovery (never resends, fails closed), … |
| 34 | [`df7743a`](https://github.com/nasnih123-web/gold-trading-system/commit/df7743a) | Settings > Security: Live Safety Gate checklist (14 checks, LIVE_ADAPTER_NOT_INCLUDED notice) and owner approval workflow (request, typed-phrase approve, revoke); component tests (… |
| 35 | [`329a326`](https://github.com/nasnih123-web/gold-trading-system/commit/329a326) | Increment 9 (auth): Argon2id with PBKDF2 rehash-on-login, sessions with absolute + idle expiry, rotation, device list, per-session / all-others / admin revocation, revoked on passw… |
| 36 | [`0e8c590`](https://github.com/nasnih123-web/gold-trading-system/commit/0e8c590) | Increment 9 (cloud hardening): owner token refused in cloud mode, cloud config validation (users auth, https CORS allowlist, DB rate limits in production), TLS enforcement + HSTS b… |
| 37 | [`4872c3b`](https://github.com/nasnih123-web/gold-trading-system/commit/4872c3b) | Tests: mark the public RFC 6238 test seed as a gitleaks false positive (not a secret) |
| 38 | [`2fec42f`](https://github.com/nasnih123-web/gold-trading-system/commit/2fec42f) | Web panel: sign-in screen with TOTP step (users/cloud mode), Settings > Security sessions & devices (revoke, sign out others), password change, MFA enrol/disable, user disable/enab… |
| 39 | [`4cf6e3b`](https://github.com/nasnih123-web/gold-trading-system/commit/4cf6e3b) | Increment 9: per-user encrypted secret store for cloud (GTS_SECRET_BACKEND=database, Fernet under GTS_DATA_ENCRYPTION_KEY, fail closed without key), migration 0013; live gate accep… |
| 40 | [`f645ac4`](https://github.com/nasnih123-web/gold-trading-system/commit/f645ac4) | Deployment architecture (not deployed): production Dockerfile (non-root, healthcheck, exec-form uvicorn with graceful shutdown), docker-compose.prod.yml (PostgreSQL 17, one-shot mi… |
| 41 | [`8c56911`](https://github.com/nasnih123-web/gold-trading-system/commit/8c56911) | Docs: DEPLOYMENT.md (architecture, secure config, migration procedure, health/shutdown/monitoring, limits, verified vs not), SECURITY.md (controls with their tests), BACKUP_RESTORE… |
| 42 | [`0b0bd51`](https://github.com/nasnih123-web/gold-trading-system/commit/0b0bd51) | XSS review: strategy code highlighter rewritten as a single-pass tokenizer that escapes every character (was a regex chain escaping only & and <); test with injection payloads; SEC… |
| 43 | [`eea1680`](https://github.com/nasnih123-web/gold-trading-system/commit/eea1680) | CI deploy job: use the non-loopback test host gts.test (curl --resolve) - cloud mode rightly refuses loopback CORS origins |
| 44 | [`5d0379a`](https://github.com/nasnih123-web/gold-trading-system/commit/5d0379a) | Increment 8 + 9 reports (per-item status), evidence (pytest output, no-live-adapter grep, backup/restore run, CI runs) with SHA-256 sums; KNOWN_ISSUES #43 FIXED, #61-#72 added |
| 45 | [`e65785c`](https://github.com/nasnih123-web/gold-trading-system/commit/e65785c) | Increment 10: upgrade test from a real v1.0.0 database (0005 -> head) on SQLite and PostgreSQL; fixtures generated by the v1.0.0 code (tag v1.0.0) with the generator script |
| 46 | [`3c127c7`](https://github.com/nasnih123-web/gold-trading-system/commit/3c127c7) | Increment 10: version 1.1.0-rc.1 everywhere (backend, frontend, desktop, Cargo, Tauri; MSI 1.1.0.1), CHANGELOG + bilingual release notes, release-version test; About shows '—' when… |
| 47 | [`fc28f7e`](https://github.com/nasnih123-web/gold-trading-system/commit/fc28f7e) | Increment 10: hash-locked Python dependencies (requirements.lock for the app/sidecar, requirements-dev.lock adds test tools + PyInstaller), generated by uv pip compile --universal … |
| 48 | [`4e0f856`](https://github.com/nasnih123-web/gold-trading-system/commit/4e0f856) | Increment 10: npm production audit gate with dated, reasoned exceptions (ECharts Lines-tooltip XSS not reachable, guarded by a test); override pins the patched MCP server SDK ^2.3.… |
| 49 | [`955e81e`](https://github.com/nasnih123-web/gold-trading-system/commit/955e81e) | Increment 10: license inventory script for the release (Python lock, npm production packages, cargo metadata); exits 1 on an undeclared license |
| 50 | [`20d1db4`](https://github.com/nasnih123-web/gold-trading-system/commit/20d1db4) | Increment 10 CI: hash-locked installs (--require-hashes), pip-audit + npm audit gates, MCP-not-in-dist check, CycloneDX SBOMs and license inventories (Python/npm/Rust) as artifacts… |
| 51 | [`aa75ad4`](https://github.com/nasnih123-web/gold-trading-system/commit/aa75ad4) | Increment 10 docs: README (1.1.0-rc.1, upgrade, new features, Python 3.12 + hash locks, CI scope) and a bilingual user guide (install/upgrade/uninstall, forward testing, MT5 read-o… |
| 52 | [`8077e00`](https://github.com/nasnih123-web/gold-trading-system/commit/8077e00) | Increment 10 docs: ROADMAP status as of 1.1.0-rc.1 (phases, owner decisions, next steps) |
| 53 | [`d0733f7`](https://github.com/nasnih123-web/gold-trading-system/commit/d0733f7) | Increment 10 CI: upgrade test seeds the installed v1.0.0 with the v1.0.0 fixture database (built by v1.0.0 code via its API) and restarts v1.0.0 on it, so the upgrade carries real … |
| 54 | [`36d5616`](https://github.com/nasnih123-web/gold-trading-system/commit/36d5616) | Increment 10 docs: KNOWN_ISSUES #73-#80 (MSI version/upgrade, ECharts exception, MCP override, psycopg LGPL notice, audit scope, runner-only installer tests, no tag/release, indepe… |
| 55 | [`113a538`](https://github.com/nasnih123-web/gold-trading-system/commit/113a538) | Increment 10 CI: keep pip-audit's verdict (stderr) in the pip-audit.txt artifact and fail on its exit code explicitly |
| 56 | [`c6c32ad`](https://github.com/nasnih123-web/gold-trading-system/commit/c6c32ad) | Increment 10 evidence: local full backend suite, ruff/mypy, pip-audit, npm audit gate, license inventories, CI run 51181928191 excerpts, SBOM + license artifacts of that run, SHA25… |
| 57 | [`34afbe9`](https://github.com/nasnih123-web/gold-trading-system/commit/34afbe9) | Increment 10 report: per-item status (CI, Windows install/upgrade/uninstall, GPU NOT TESTED, dependency audit, SBOM, licenses, docs), CI runs, RC artifact hashes, remaining owner d… |
| 58 | [`9f70f4c`](https://github.com/nasnih123-web/gold-trading-system/commit/9f70f4c) | Final roadmap completion report (Increments 0-10): phase status, tests, regressions, open and untested items, security and release status, DB changes, consolidated owner decisions,… |

Then `51de2ef` (PR link in this report), followed by the review fixes (details in [REVIEW_FIXES](reports/REVIEW_FIXES.md)):

| # | Commit | Subject |
|---|---|---|
| 60 | [`014f5fb`](https://github.com/nasnih123-web/gold-trading-system/commit/014f5fb) | Tenant isolation (review B1): strategy-version ownership on /backtests, /backtests/walk-forward, /signals/scan; strategy ownership on order strategy_id; foreign IDs answer 404 |
| 61 | [`599ade0`](https://github.com/nasnih123-web/gold-trading-system/commit/599ade0) | Tests (review B1): systematic tenant-isolation test over every route taking a resource ID (coverage enforced by route enumeration) and the reviewer's PoC as a regression test |
| 62 | [`2d8acc4`](https://github.com/nasnih123-web/gold-trading-system/commit/2d8acc4) | Live Safety Gate in code (review N1): ExecutionCoordinator.submit/cancel call assert_live_allowed() before any non-simulator adapter call; tests |
| 63 | [`5a2955c`](https://github.com/nasnih123-web/gold-trading-system/commit/5a2955c) | MT5 read-only guard (review N2): explicit READ_ONLY_VIOLATION raise instead of assert (holds under python -O); tests |
| 64 | [`4012027`](https://github.com/nasnih123-web/gold-trading-system/commit/4012027) | Tests: ruff S603 noqa on the python -O guard test (fixed literal command) |
| 65 | [`3e50120`](https://github.com/nasnih123-web/gold-trading-system/commit/3e50120) | Cloud production refuses GTS_REQUIRE_TLS=false (review N3); test |
| 66 | [`aa51407`](https://github.com/nasnih123-web/gold-trading-system/commit/aa51407) | Migration 0012 downgrade (review N4): refuse up front with a clear message when per-user duplicate idempotency keys exist (no data rewritten); test |
| 67 | [`c1e55c3`](https://github.com/nasnih123-web/gold-trading-system/commit/c1e55c3) | DEMO provenance (review N7): equity, P&L, positions and portfolio totals derived from DEMO quotes carry provenance=DEMO, demo_derived and a warning; fill/close price source recorded; test |
| 68 | [`30603a0`](https://github.com/nasnih123-web/gold-trading-system/commit/30603a0) | Upgrade echarts 5.6.0 -> 6.1.0 (fixed for GHSA-fgmj-fm8m-jvvx, review B2); typecheck, lint, 85+1 vitest and build green; npm audit --omit=dev: 0 advisories |
| 69 | [`de7ac28`](https://github.com/nasnih123-web/gold-trading-system/commit/de7ac28) | npm audit gate (review B2): remove the unapproved echarts exception; an exception now counts only with the owner's recorded approval, otherwise FAIL as PENDING OWNER DECISION; tests |
| 70 | [`26fd2c1`](https://github.com/nasnih123-web/gold-trading-system/commit/26fd2c1) | UI DEMO provenance (review N7): DEMO badge/notice on equity and P&L derived from DEMO quotes (Accounts, Dashboard, Trading desk, Trades, Risk drawdown panel); tests |
| 71 | [`9093737`](https://github.com/nasnih123-web/gold-trading-system/commit/9093737) | Docs (review B1/B2): MSI 1.1.0.1 back to OWNER DECISION (pending); ECharts exception removed (echarts 6.1.0); tenant-isolation wording matches the tests; KNOWN_ISSUES #73/#74/#80, new #81/#82; CHANGELOG |
| 72 | [`0907087`](https://github.com/nasnih123-web/gold-trading-system/commit/0907087) | Evidence (review N6): remove the empty pip-audit.txt copied from run 51181928191; add the verbatim pip-audit verdict of the reviewed-head CI run 51185049870; SHA256SUMS updated |

and the commit that updated this report; see the PR's commit list.

## 14. Files

229 files added, 61 files changed, 0 other (renamed/deleted) vs `main` `6972943`.

<details><summary>Files added (229)</summary>

- `.gitleaksignore`
- `CHANGELOG.md`
- `backend/alembic/versions/0006_risk_engine.py`
- `backend/alembic/versions/0007_market_data.py`
- `backend/alembic/versions/0008_news.py`
- `backend/alembic/versions/0009_chart_builder.py`
- `backend/alembic/versions/0010_forward_testing.py`
- `backend/alembic/versions/0011_live_readiness.py`
- `backend/alembic/versions/0012_cloud_security.py`
- `backend/alembic/versions/0013_user_secrets.py`
- `backend/app/api/routes/builder.py`
- `backend/app/api/routes/chart.py`
- `backend/app/api/routes/forward.py`
- `backend/app/api/routes/live.py`
- `backend/app/api/routes/news.py`
- `backend/app/core/http.py`
- `backend/app/core/mfa.py`
- `backend/app/core/ratelimit.py`
- `backend/app/modules/audit/guard.py`
- `backend/app/modules/execution/broker.py`
- `backend/app/modules/execution/coordinator.py`
- `backend/app/modules/execution/lifecycle.py`
- `backend/app/modules/execution/simulator.py`
- `backend/app/modules/forward/__init__.py`
- `backend/app/modules/forward/metrics.py`
- `backend/app/modules/market_data/adapters.py`
- `backend/app/modules/market_data/iran.py`
- `backend/app/modules/market_data/provenance.py`
- `backend/app/modules/market_data/providers.py`
- `backend/app/modules/market_data/timeseries.py`
- `backend/app/modules/news/core.py`
- `backend/app/modules/news/prompt_safety.py`
- `backend/app/modules/news/sources.py`
- `backend/app/modules/smc/__init__.py`
- `backend/app/modules/smc/analyze.py`
- `backend/app/modules/smc/common.py`
- `backend/app/modules/smc/fvg.py`
- `backend/app/modules/smc/liquidity.py`
- `backend/app/modules/smc/order_blocks.py`
- `backend/app/modules/smc/structure.py`
- `backend/app/modules/smc/swings.py`
- `backend/app/modules/smc/zones.py`
- `backend/app/modules/strategy_builder/graph.py`
- `backend/app/modules/strategy_builder/mql5.py`
- `backend/app/modules/strategy_builder/nl.py`
- `backend/app/services/forward.py`
- `backend/app/services/live_gate.py`
- `backend/app/services/market_feed.py`
- `backend/app/services/news_feed.py`
- `backend/app/services/ownership.py`
- `backend/app/services/paper_loop.py`
- `backend/app/services/risk_engine.py`
- `backend/requirements-build.txt`
- `backend/requirements-dev.lock`
- `backend/requirements.lock`
- `backend/tests/fixtures/fake_mt5.py`
- `backend/tests/fixtures/news/README.md`
- `backend/tests/fixtures/news/bea_excerpt.ics`
- `backend/tests/fixtures/news/bls_excerpt.ics`
- `backend/tests/fixtures/news/fmp_fixture.json`
- `backend/tests/fixtures/news/irna_fixture.xml`
- `backend/tests/fixtures/v1_0_0/README.md`
- `backend/tests/fixtures/v1_0_0/generate_v1_0_0_db.py`
- `backend/tests/fixtures/v1_0_0/gts_v1.0.0_postgres.sql`
- `backend/tests/fixtures/v1_0_0/gts_v1.0.0_sqlite.sql`
- `backend/tests/test_inc01_risk_engine.py`
- `backend/tests/test_inc02_market_data.py`
- `backend/tests/test_inc03_news.py`
- `backend/tests/test_inc04_05_postgres.py`
- `backend/tests/test_inc04_chart_api.py`
- `backend/tests/test_inc04_smc.py`
- `backend/tests/test_inc05_builder.py`
- `backend/tests/test_inc06_forward.py`
- `backend/tests/test_inc06_postgres.py`
- `backend/tests/test_inc07_mt5.py`
- `backend/tests/test_inc08_live_readiness.py`
- `backend/tests/test_inc09_migration.py`
- `backend/tests/test_inc09_security.py`
- `backend/tests/test_inc10_release.py`
- `backend/tests/test_inc10_upgrade_v100.py`
- `backend/tests/test_review_demo_provenance.py`
- `backend/tests/test_review_npm_audit_gate.py`
- `backend/tests/test_review_tenant_isolation.py`
- `docs/BACKUP_RESTORE.md`
- `docs/DEPLOYMENT.md`
- `docs/FINAL_ROADMAP_COMPLETION_REPORT.md`
- `docs/SECURITY.md`
- `docs/USER_GUIDE.md`
- `docs/algorithms/SMC.md`
- `docs/reports/BASELINE_AUDIT.md`
- `docs/reports/INCREMENT_01_RISK_ENGINE.md`
- `docs/reports/INCREMENT_02_MARKET_DATA.md`
- `docs/reports/INCREMENT_03_NEWS.md`
- `docs/reports/INCREMENT_04_CHART_SMC.md`
- `docs/reports/INCREMENT_05_STRATEGY_BUILDER.md`
- `docs/reports/INCREMENT_06_FORWARD_TESTING.md`
- `docs/reports/INCREMENT_07_MT5.md`
- `docs/reports/INCREMENT_08_LIVE_READINESS.md`
- `docs/reports/INCREMENT_09_CLOUD.md`
- `docs/reports/INCREMENT_10_RELEASE.md`
- `docs/reports/REVIEW_FIXES.md`
- `docs/reports/evidence/inc00/SHA256SUMS.txt`
- `docs/reports/evidence/inc00/baseline_alembic_pg.txt`
- `docs/reports/evidence/inc00/baseline_fe_lint.txt`
- `docs/reports/evidence/inc00/baseline_fe_typecheck.txt`
- `docs/reports/evidence/inc00/baseline_fe_vitest.txt`
- `docs/reports/evidence/inc00/baseline_mypy.txt`
- `docs/reports/evidence/inc00/baseline_pytest.txt`
- `docs/reports/evidence/inc00/baseline_pytest_pg.txt`
- `docs/reports/evidence/inc00/baseline_ruff.txt`
- `docs/reports/evidence/inc01/CI_RUNS.md`
- `docs/reports/evidence/inc01/SHA256SUMS.txt`
- `docs/reports/evidence/inc01/inc01_alembic_pg.txt`
- `docs/reports/evidence/inc01/inc01_fe_build.txt`
- `docs/reports/evidence/inc01/inc01_fe_lint.txt`
- `docs/reports/evidence/inc01/inc01_fe_typecheck.txt`
- `docs/reports/evidence/inc01/inc01_fe_vitest.txt`
- `docs/reports/evidence/inc01/inc01_mypy.txt`
- `docs/reports/evidence/inc01/inc01_negative_control_no_lock.txt`
- `docs/reports/evidence/inc01/inc01_pytest_pg.txt`
- `docs/reports/evidence/inc01/inc01_pytest_sqlite.txt`
- `docs/reports/evidence/inc01/inc01_ruff.txt`
- `docs/reports/evidence/inc02/CI_RUNS.md`
- `docs/reports/evidence/inc02/SHA256SUMS.txt`
- `docs/reports/evidence/inc02/inc02_pytest_market_data.txt`
- `docs/reports/evidence/inc03/CI_RUNS.md`
- `docs/reports/evidence/inc03/SHA256SUMS.txt`
- `docs/reports/evidence/inc03/inc03_alembic_pg.txt`
- `docs/reports/evidence/inc03/inc03_fe_build.txt`
- `docs/reports/evidence/inc03/inc03_fe_lint.txt`
- `docs/reports/evidence/inc03/inc03_fe_typecheck.txt`
- `docs/reports/evidence/inc03/inc03_fe_vitest.txt`
- `docs/reports/evidence/inc03/inc03_mypy.txt`
- `docs/reports/evidence/inc03/inc03_pytest_news.txt`
- `docs/reports/evidence/inc03/inc03_pytest_pg.txt`
- `docs/reports/evidence/inc03/inc03_pytest_sqlite_full.txt`
- `docs/reports/evidence/inc03/inc03_ruff.txt`
- `docs/reports/evidence/inc04/CI_RUNS.md`
- `docs/reports/evidence/inc04/SHA256SUMS.txt`
- `docs/reports/evidence/inc04/inc04_05_alembic_pg_local.txt`
- `docs/reports/evidence/inc04/inc04_05_pytest_pg_local.txt`
- `docs/reports/evidence/inc04/inc04_05_pytest_sqlite_full.txt`
- `docs/reports/evidence/inc04/inc04_05_ruff_mypy.txt`
- `docs/reports/evidence/inc04/inc04_pytest_smc_chart.txt`
- `docs/reports/evidence/inc05/CI_RUNS.md`
- `docs/reports/evidence/inc05/SHA256SUMS.txt`
- `docs/reports/evidence/inc05/inc04_05_fe_typecheck_lint.txt`
- `docs/reports/evidence/inc05/inc04_05_fe_vitest.txt`
- `docs/reports/evidence/inc05/inc05_pytest_builder.txt`
- `docs/reports/evidence/inc06/CI_RUNS.md`
- `docs/reports/evidence/inc06/SHA256SUMS.txt`
- `docs/reports/evidence/inc06/inc06_pytest_forward_sqlite_postgres.txt`
- `docs/reports/evidence/inc07/CI_RUNS.md`
- `docs/reports/evidence/inc07/SHA256SUMS.txt`
- `docs/reports/evidence/inc07/full_backend_suite_local_sqlite.txt`
- `docs/reports/evidence/inc07/inc07_no_order_calls_grep.txt`
- `docs/reports/evidence/inc07/inc07_pytest_mt5_fixture.txt`
- `docs/reports/evidence/inc08/CI_RUNS.md`
- `docs/reports/evidence/inc08/SHA256SUMS.txt`
- `docs/reports/evidence/inc08/inc08_no_live_adapter_grep.txt`
- `docs/reports/evidence/inc08/inc08_pytest_simulator.txt`
- `docs/reports/evidence/inc09/CI_RUNS.md`
- `docs/reports/evidence/inc09/SHA256SUMS.txt`
- `docs/reports/evidence/inc09/backup_restore_local_pg17.txt`
- `docs/reports/evidence/inc09/full_backend_suite_local_sqlite.txt`
- `docs/reports/evidence/inc09/inc09_pytest_security.txt`
- `docs/reports/evidence/inc10/CI_RUNS.md`
- `docs/reports/evidence/inc10/SHA256SUMS.txt`
- `docs/reports/evidence/inc10/ci_51181928191_backend.txt`
- `docs/reports/evidence/inc10/ci_51181928191_deploy.txt`
- `docs/reports/evidence/inc10/ci_51181928191_frontend.txt`
- `docs/reports/evidence/inc10/ci_51181928191_windows.txt`
- `docs/reports/evidence/inc10/full_backend_suite_local_sqlite.txt`
- `docs/reports/evidence/inc10/licenses-npm-local.md`
- `docs/reports/evidence/inc10/licenses-python-local.md`
- `docs/reports/evidence/inc10/npm_audit_gate_local.txt`
- `docs/reports/evidence/inc10/pip_audit_ci_run51185049870.txt`
- `docs/reports/evidence/inc10/pip_audit_local.txt`
- `docs/reports/evidence/inc10/ruff_mypy_local.txt`
- `docs/reports/evidence/inc10/sbom_run51181928191/backend/SHA256SUMS.txt`
- `docs/reports/evidence/inc10/sbom_run51181928191/backend/licenses-python.md`
- `docs/reports/evidence/inc10/sbom_run51181928191/backend/sbom-python.cdx.json`
- `docs/reports/evidence/inc10/sbom_run51181928191/frontend/SHA256SUMS.txt`
- `docs/reports/evidence/inc10/sbom_run51181928191/frontend/licenses-npm.md`
- `docs/reports/evidence/inc10/sbom_run51181928191/frontend/sbom-npm.cdx.json`
- `docs/reports/evidence/inc10/sbom_run51181928191/windows/SHA256SUMS.txt`
- `docs/reports/evidence/inc10/sbom_run51181928191/windows/licenses-rust.md`
- `docs/reports/evidence/inc10/sbom_run51181928191/windows/sbom-rust.cdx.json`
- `docs/research/BROKER_OPTIONS.md`
- `docs/research/CLOUD_HOSTING_OPTIONS.md`
- `docs/research/CODE_SIGNING_OPTIONS.md`
- `docs/research/LICENSE_OPTIONS.md`
- `docs/research/MARKET_DATA_PROVIDERS.md`
- `docs/research/NEWS_CALENDAR_PROVIDERS.md`
- `frontend/src/features/ForwardTest.tsx`
- `frontend/src/features/LiveGate.tsx`
- `frontend/src/features/MarketProviders.tsx`
- `frontend/src/features/Mt5Health.tsx`
- `frontend/src/features/RiskDrawdown.tsx`
- `frontend/src/features/SecuritySessions.tsx`
- `frontend/src/features/SignIn.tsx`
- `frontend/src/features/builder/FlowCanvas.tsx`
- `frontend/src/features/builder/graph.ts`
- `frontend/src/features/builder/highlight.ts`
- `frontend/src/features/chart/DrawingPanel.tsx`
- `frontend/src/features/chart/drawings.ts`
- `frontend/tests/chart-drawings.test.tsx`
- `frontend/tests/flow-canvas.test.tsx`
- `frontend/tests/forward.test.tsx`
- `frontend/tests/highlight-xss.test.ts`
- `frontend/tests/live-gate.test.tsx`
- `frontend/tests/market-data.test.tsx`
- `frontend/tests/mt5-health.test.tsx`
- `frontend/tests/news.test.tsx`
- `frontend/tests/release-audit.test.ts`
- `frontend/tests/risk-drawdown.test.tsx`
- `frontend/tests/security-sessions.test.tsx`
- `infrastructure/deployment/.env.example`
- `infrastructure/deployment/Caddyfile`
- `infrastructure/deployment/docker-compose.prod.yml`
- `infrastructure/docker/Dockerfile`
- `infrastructure/scripts/backup.sh`
- `infrastructure/scripts/restore.sh`
- `infrastructure/scripts/test_backup_restore.sh`
- `scripts/ci/windows_uninstall_test.ps1`
- `scripts/ci/windows_upgrade_test.ps1`
- `scripts/release/licenses.py`
- `scripts/release/npm-audit-exceptions.json`
- `scripts/release/npm_audit_gate.py`

</details>

<details><summary>Files changed (61)</summary>

- `.github/workflows/ci.yml`
- `KNOWN_ISSUES.md`
- `README.md`
- `backend/app/__init__.py`
- `backend/app/api/routes/auth.py`
- `backend/app/api/routes/backtests.py`
- `backend/app/api/routes/datasets.py`
- `backend/app/api/routes/execution.py`
- `backend/app/api/routes/health.py`
- `backend/app/api/routes/instruments.py`
- `backend/app/api/routes/market.py`
- `backend/app/api/routes/settings.py`
- `backend/app/api/routes/strategies.py`
- `backend/app/api/routes/trading.py`
- `backend/app/core/config.py`
- `backend/app/core/logging.py`
- `backend/app/core/safety.py`
- `backend/app/core/secrets.py`
- `backend/app/core/security.py`
- `backend/app/main.py`
- `backend/app/models/__init__.py`
- `backend/app/models/entities.py`
- `backend/app/modules/connectors/mt5.py`
- `backend/app/modules/connectors/registry.py`
- `backend/app/modules/execution/interfaces.py`
- `backend/app/modules/instruments/contract.py`
- `backend/app/modules/strategy_builder/pine.py`
- `backend/app/services/demo_data.py`
- `backend/app/services/quotes.py`
- `backend/app/services/trading.py`
- `backend/pyproject.toml`
- `backend/requirements.txt`
- `backend/tests/test_api.py`
- `backend/tests/test_postgres.py`
- `backend/tests/test_v1_auth_ai.py`
- `desktop/package-lock.json`
- `desktop/package.json`
- `desktop/src-tauri/Cargo.lock`
- `desktop/src-tauri/Cargo.toml`
- `desktop/src-tauri/tauri.conf.json`
- `docs/RELEASE_NOTES.md`
- `docs/ROADMAP.md`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/src/app/App.tsx`
- `frontend/src/app/nav.tsx`
- `frontend/src/design-system/chart.tsx`
- `frontend/src/features/Accounts.tsx`
- `frontend/src/features/Builder.tsx`
- `frontend/src/features/ChartPage.tsx`
- `frontend/src/features/ContractSpecs.tsx`
- `frontend/src/features/Dashboard.tsx`
- `frontend/src/features/Markets.tsx`
- `frontend/src/features/News.tsx`
- `frontend/src/features/Risk.tsx`
- `frontend/src/features/Settings.tsx`
- `frontend/src/features/Trades.tsx`
- `frontend/src/features/TradingDesk.tsx`
- `frontend/src/features/common.tsx`
- `frontend/src/i18n/index.tsx`
- `frontend/src/services/api.ts`

</details>

## Appendix A — every roadmap item (generated from the increment reports)

The status is the first status word of the item's row in its increment report, where the evidence (file, test name,
CI run) is given. "PASS (simulator)" / "FIXED (fake)" mean tested only against the labelled simulator, fake module or
FIXTURE data — never REAL-TESTED.

| Inc | Item | Status (as reported) | Report |
|---|---|---|---|
| 0 | Backend lint | PASS (0 issues) | [BASELINE_AUDIT.md](reports/BASELINE_AUDIT.md) |
| 0 | Backend types | PASS (81 files, 0 issues) | [BASELINE_AUDIT.md](reports/BASELINE_AUDIT.md) |
| 0 | Alembic on PostgreSQL 17.x (local) | PASS | [BASELINE_AUDIT.md](reports/BASELINE_AUDIT.md) |
| 0 | Frontend types | PASS | [BASELINE_AUDIT.md](reports/BASELINE_AUDIT.md) |
| 0 | Frontend lint | PASS | [BASELINE_AUDIT.md](reports/BASELINE_AUDIT.md) |
| 0 | Frontend build | CI-VERIFIED on main (run 50940228750); not re-run locally at baseline | [BASELINE_AUDIT.md](reports/BASELINE_AUDIT.md) |
| 0 | Rust `cargo test` | NOT TESTED locally (no Rust toolchain in the sandbox); CI-VERIFIED … | [BASELINE_AUDIT.md](reports/BASELINE_AUDIT.md) |
| 1 | 3.1 Unified equity (balance, realized/unrealized, commission, swap, FX, quote time) | FIXED (R1, R11, R13) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.1 Swap *accrual* on open paper positions (nightly financing posted to the ledger) | OPEN — swap is in the spec, in per-trade risk and in equity if SWAP… | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.2 Max drawdown: HWM, open+closed trades, breach detection, halt, time/value/reason, resume + owner re-app… | FIXED (R3) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.2 Period boundaries (UTC day / ISO week) and the 300 s quote-age default | OWNER DECISION — implemented, documented and configurable (age); ow… | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.3 Risk per trade (SL distance, contract size, tick size/value, spread, commission, swap, slippage, accoun… | FIXED (R12, R13) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.4 Aggregate risk per position with its own spec / profile / currency / FX / SL / volume / costs | FIXED (R2) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.5 Margin & volume (max/min/step, leverage, margin rate, contract size, notional, free margin, equity, FX;… | FIXED (R4, R5, R14) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.6 Pending revalidation (emergency, status/idempotency, quote, volume, margin, max positions, risk, reject… | FIXED (R6) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.6 Pending orders/SL/TP processed without a page polling | FIXED (R7) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.7 Idempotency unique constraint, atomic transaction, duplicates, no double fill, max-positions locking, S… | FIXED (R8, R9, R10) — concurrency tests on SQLite (local + CI) and … | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.7 Migration valid on both databases | PASS | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.8 No-SL trades under a mandatory stop policy | FIXED (R16) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.8 Restart in emergency state | PASS (already persisted; now tested) | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | 3.8 Regression on all existing tests | PASS | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | Risk page shows drawdown state / halt / resume | FIXED | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | R15 Loss-limit windows | FIXED (documented: rolling 24 h/7 d/30 d of TRADE_PNL+COMMISSION+SW… | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | R17 Incomplete spec inside the gate fails open | FIXED — gate raises / records a violation | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | R18 `account_out` used the request owner | FIXED — uses the account's user | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | R19 Idempotency key unique across all users | OPEN — kept global (safe, never mixes tenants' orders); per-tenant … | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | Live trading lock | PASS — unchanged; `test_live_stays_locked_with_the_new_engine`, `te… | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | Real-account / real-market verification | NOT TESTED — paper only, manual/DEMO quotes; no broker or data prov… | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | Accepted final risk-limit values | OWNER DECISION — no limit is pre-filled; fields stay empty until th… | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | ruff | PASS | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | mypy (83 files) | PASS | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | frontend typecheck / lint | PASS | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 1 | vite build | PASS | [INCREMENT_01_RISK_ENGINE.md](reports/INCREMENT_01_RISK_ENGINE.md) |
| 2 | 4.1 Provider interface + registry | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.1 Health, connection status, last update | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.1 Source + receive timestamps, staleness | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.1 Retry / back-off / reconnection | FIXED (polling adapters: reconnection = next successful poll after … | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.1 Rate-limit handling | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.1 Failover | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.1 Provenance labels + data-quality score | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.1 One provider failing never crashes the app | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.2 XAUUSD / XAGUSD adapters (bid, ask, last, spread, volume, timestamp, provider, quality, REALTIME/DELAYED) | PARTIAL — implemented for OANDA v20 (bid/ask, REALTIME) and Twelve … | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.2 DXY | OWNER DECISION — instrument exists; no adapter maps it by default b… | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.3 Iranian model (18k/24k gram, mazaneh/mesghal, Emami/Bahar/nim/rob/gerami, free USD), explicit conversio… | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.3 Navasan adapter (key-gated) | PARTIAL — FIXTURE-tested; Toman→IRR assumption and HTTP-only endpoi… | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.3 24k gram from a provider | OPEN — Navasan has no 24k code; IR-GOLD24 stays DEMO/MANUAL; a deri… | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.4 Provider research / comparison, no scraping, NOT_CONFIGURED until chosen | PASS — `docs/research/MARKET_DATA_PROVIDERS.md`; TGJU (terms forbid… | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.4 Provider choice | OWNER DECISION | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.5 Ticks (if supported), OHLC M1…W1 | FIXED (ticks from polled quotes; OHLC aggregated from ticks; datase… | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.5 Dataset hash / reproducibility, UTC-aware storage | PASS (existing) / FIXED for streaming import | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.5 Gap reporting | FIXED (series gaps + incremental validator identical to `validate`) | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | 4.5 Chunked / streaming large CSV import (KNOWN_ISSUES #29) | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | Chunked upload UI | OPEN — API only; the Data page still uses the one-shot import (≤ 30… | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | Markets / Chart pages show provider status, provenance, staleness honestly | FIXED | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | Migration `0007` on SQLite + PostgreSQL | PASS | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | Streaming quotes (WebSocket) | OPEN — polling only (default 60 s); OANDA streaming / Twelve Data W… | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | Real-provider verification | NOT TESTED — requires the owner's key | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 2 | Live trading lock | PASS — unchanged; no adapter can send orders (read-only interfaces) | [INCREMENT_02_MARKET_DATA.md](reports/INCREMENT_02_MARKET_DATA.md) |
| 3 | News provider interface + economic calendar provider interface | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Normalization, publication / event time, country, currency, impact, actual / forecast / previous / revision… | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Gold-relevant categories (FOMC, Fed, CPI, PCE, NFP, unemployment, GDP, rates, inflation, USD) | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Duplicate detection | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Source attribution + trust | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Old news never shown as new | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Official schedule adapters (FOMC, BLS, BEA) | PARTIAL — parsers verified on real official files saved 2026-12-22;… | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | RSS adapter (IRNA, attribution) | PARTIAL — FIXTURE-tested; live feed NOT TESTED; disabled by default | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Paid calendar adapter, key-gated, NOT_CONFIGURED | PASS (NOT_CONFIGURED without key; FIXTURE-tested with a key; live s… | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Consensus forecasts | OWNER DECISION — official sources do not publish them; needs a paid… | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Iranian economy / FX / gold news | PARTIAL — IRNA economy RSS; no Iranian calendar source with a docum… | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | External text untrusted in AI prompts + prompt-injection test | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | UI daily / weekly calendar; impact / currency / country filters | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | News markers on chart | FIXED (HIGH events mapped to the first bar at/after the event, togg… | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Publication & ingest time, source and trust shown | FIXED | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | High-impact alerts | FIXED (notification once per event + page banner) | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | fa / en, RTL / LTR | PASS — all new strings bilingual, external text rendered `dir="auto… | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Migration `0008` SQLite + PostgreSQL | PASS | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | AI news brief with a real model | NOT TESTED — no AI key; gateway mocked | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | ruff | PASS | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | mypy (94 files) | PASS | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | Alembic PostgreSQL 17 (local): downgrade base → upgrade → check → downgrade 0006 → upgrade | PASS | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | frontend typecheck / lint | PASS | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 3 | vite build | PASS | [INCREMENT_03_NEWS.md](reports/INCREMENT_03_NEWS.md) |
| 4 | Horizontal, trend, vertical, rectangle, ray, Fib retracement, Fib extension, text, price label, S/R zone | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Create (click-to-place) | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Edit (colour, width, dash, label text, prices) | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Move | PARTIAL | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Delete | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Save / restore from the DB (not browser memory) | FIXED / CI-VERIFIED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Show / hide | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Bound to symbol + timeframe | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Owned by user and account | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Lost-update protection | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Validation | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Real mouse interaction in WebView2 | NOT TESTED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Swing high / low | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | HH / HL / LH / LL (+EQH/EQL) | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | BOS / CHoCH | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | FVG bull/bear, range, created time, filled/unfilled, mitigation | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Order Block bull/bear, range, documented formation rule, validity/invalidation | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Equal highs / lows | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Liquidity sweep | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Premium / discount | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Session high / low | FIXED (limited) | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Closed candles only; separate provisional mode | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Heuristic labelling | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Chart overlay with toggles | FIXED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Synthetic structured unit data per detector | PASS | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Real-provenance integration data | NOT TESTED | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Boundary | PASS | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Repainting | PASS | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Look-ahead | PASS | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Timeframe change | PASS | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 4 | Concurrent multi-symbol | PASS | [INCREMENT_04_CHART_SMC.md](reports/INCREMENT_04_CHART_SMC.md) |
| 5 | Node types: Indicator, Price Input, Comparison, AND, OR, Cross Above/Below, Entry, Exit, Stop Loss, Take Pr… | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Add / remove nodes | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Connect nodes (typed ports) | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Connection validation | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Cycle detection | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Type checking | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Save / reload graph | FIXED / CI-VERIFIED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Versioning | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Compile + visible errors | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Publish as strategy | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Graph → existing StrategyDefinition | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Deterministic | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | No eval / exec / external code; Pine/MQL5 never run | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Unsupported nodes rejected clearly | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Schema validation | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Type validation | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Rule validation | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Indicator dependency validation | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Risk validation | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Source version + compiler version | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Representability limit | OPEN | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Risk-constraint enforcement | PARTIAL | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Pine → DSL extended | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | No claim of full conversion | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | MQL5 static analyzer / limited parser | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | AI drafts from user text | FIXED (needs key) | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Draft passes the backend validator | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | AI cannot change the risk policy | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | AI cannot send orders | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Output not executed directly | PASS | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Reviewable, saved version | FIXED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 5 | Live AI provider run | NOT TESTED | [INCREMENT_05_STRATEGY_BUILDER.md](reports/INCREMENT_05_STRATEGY_BUILDER.md) |
| 6 | Choose strategy version | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Choose symbol | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Choose timeframe | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Choose provider or dataset | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Signal only on valid new data | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Record decision at occurrence time | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Entry / exit price | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Spread and slippage | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Commission and swap | FIXED / OWNER DECISION | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Paper position | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Record result | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Performance report | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Backtest vs forward | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `forward_runs.strategy_definition_sha256` (canonical SHA-256), re-checked every step | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `strategy_version_id` + `strategy_version` | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `engine_version = forward-engine/1.0.0` | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `data_source`, `data_class`, `provider_id` / `dataset_id` (+ dataset SHA-256 in config) | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `forward_decisions.bar_close_time` | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `config_sha256` over mode, version, definition hash, symbol, timeframe, source, class, engine, cost model | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `result_sha256` over metrics + trades (report) | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `forward_decisions.decided_at` | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | `forward_decisions.executed_at`, `forward_trades.entry_time / exit_time` | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | each decision's `record_sha256` chains to the previous (genesis = config hash); `GET /forward/runs/{id}/ver… | FIXED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | — | OPEN (#56) | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Stop / restart does not re-run a signal | FIXED / CI-VERIFIED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | No duplicate orders after a crash | FIXED / CI-VERIFIED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | DB refuses a second decision for a bar | FIXED / CI-VERIFIED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Concurrency | FIXED / CI-VERIFIED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | No look-ahead | PASS | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | No live market-data provider is connected: LIVE forward tested only on FIXTURE ticks; no real forward resul… | BLOCKED (owner provider decision, #35) | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | LIVE needs indicator warm-up from the provider's own ticks (no dataset prepended); fixed volume only (no ri… | OPEN | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Immutability is application-level + hash chain; no DB triggers / append-only role | OPEN | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Rolling realized-loss windows of the risk gate use wall-clock ledger times, so in REPLAY they do not follow… | OPEN | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Swap rollover time assumed 00:00 UTC | OWNER DECISION | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 6 | Forward page not exercised in a real WebView2 / desktop session | NOT TESTED | [INCREMENT_06_FORWARD_TESTING.md](reports/INCREMENT_06_FORWARD_TESTING.md) |
| 7 | Terminal connect | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Login verification | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Server verification | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Account information | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Account currency / leverage / margin / free margin | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Symbol specification (contract size, tick size, tick value, volume min/max/step, digits) | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Open positions | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Pending orders | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Connection health | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Reconnection | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Disconnect detection | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Last successful sync | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Error reporting | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | `account_info()` may return None | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | CONNECTED without a validated response | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Stale status trusted | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Terminal restart | FIXED (FIXTURE) | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Resources released | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Configurable symbol mapping | FIXED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Only read functions used: `READ_FUNCTIONS` = initialize, shutdown, last_error, version, terminal_info, acco… | PASS | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | AST test: no attribute or string `order_send`, `order_check`, `order_calc_*`, `positions_modify`, `symbol_s… | PASS (`test_module_has_no_order_or_modify_calls_ast_and_text`) | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Whole-backend grep for `order_send` / `order_check` → no match | PASS (`evidence/inc07/inc07_no_order_calls_grep.txt`) | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | The fake raises on any non-read attribute; recorded calls ⊆ READ_FUNCTIONS | PASS | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | `symbol_select` is not used, so the connector never changes the terminal's Market Watch; a symbol not shown… | PASS (design choice; #60) | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Live trading remains locked (`LIVE_ADAPTER_NOT_INCLUDED`) | PASS (unchanged) | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Read-only test against a real MT5 demo terminal/account | BLOCKED — no Windows MT5 terminal, no authorised demo login availab… | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Package behaviour assumptions (IPC error codes, `positions_get()` returning None vs empty tuple, `trade_tic… | NOT TESTED against the real package — taken from the package's publ… | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Real MT5 terminal / demo account never connected | BLOCKED | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | MetaTrader5 package is a process-wide singleton: one terminal link per backend process (one MT5 account at … | OPEN | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | A symbol missing from Market Watch returns None (the connector does not call `symbol_select`, which would c… | OPEN (by design) | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 7 | Broker choice / account country | OWNER DECISION | [INCREMENT_07_MT5.md](reports/INCREMENT_07_MT5.md) |
| 8 | Connect / Authenticate | PASS (contract + simulator) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Account state | PASS (contract + simulator) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Symbol specification | PASS (contract) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Submit / Cancel | PASS (simulator) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Order status / Position status / open orders | PASS (simulator) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Reconciliation | PASS (simulator) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Disconnect / Error handling | PASS (simulator) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Order lifecycle incl. UNKNOWN | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Persisted intent before sending | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Real broker adapter | BLOCKED / OWNER DECISION | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Owner Approval | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Broker Verification | PASS (logic) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Account Verification | PASS (logic) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Provider Verification | PARTIAL | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | USER_VERIFIED / PROVIDER_VERIFIED specs | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Complete approved risk policy | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Live Reconciliation | PASS (simulator) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Emergency Stop | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Idempotency | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Order State Recovery | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Audit Trail | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Secure Secrets | PASS (logic) | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Explicit Live Mode | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Live adapter | BLOCKED | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | No simple env flag can bypass | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Gate stays closed with everything else satisfied | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Explicit | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Audited | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Revocable / expiring | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | UI | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Tests | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | After disconnect, re-query order status from the broker | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Never send a duplicate | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Report ledger vs broker mismatch | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Fail closed on uncertainty | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Restart recovery | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Timeout, rejection, cancel paths | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Against a demo/real broker | NOT TESTED | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | All live-adapter tests on the simulator | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | No API route reaches an adapter | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | Audit log append-only (ORM) | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 8 | `client_order_id` unique per user (DB) | PASS | [INCREMENT_08_LIVE_READINESS.md](reports/INCREMENT_08_LIVE_READINESS.md) |
| 9 | Standard, resistant password hashing | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | PBKDF2 vs Argon2id review + migration | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Session expiration | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Session rotation | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Session revocation | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Device / session management | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Login brute-force protection | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Rate limit per IP and per account | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Bounded rate-limit memory | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Shared backend for multiple workers | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | MFA / TOTP | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Password change control | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Sessions of disabled users | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Owner token bypass off in cloud mode | FIXED · CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Env secrets not shared across tenants | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Strict CORS allowlist | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | TLS enforcement (cloud) | FIXED · CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | CSRF review | PASS (n/a by design) | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | XSS review | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Cookies HttpOnly/Secure/SameSite | PASS (n/a) | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | CSP kept and strengthened | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Security headers | FIXED · CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Rate limiting coordinated across workers | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Audit log not deletable / alterable | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | No sensitive data in logs | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | RBAC on every endpoint | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Tenant isolation | FIXED (gap found by review B1, fixed in `014f5fb`; systematic test `599ade0`) | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md), [REVIEW_FIXES.md](reports/REVIEW_FIXES.md) |
| 9 | KNOWN_ISSUES #43 idempotency key per user | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | PostgreSQL production | CI-VERIFIED (throwaway runner) | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Secure configuration | FIXED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Reverse proxy | CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | TLS | CI-VERIFIED (internal CA) | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Health checks | CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Graceful shutdown | CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Backup / Restore | CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Migration | CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Monitoring | PARTIAL | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Error reporting | PARTIAL | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Resource limits | CI-VERIFIED | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Public deploy | OWNER DECISION | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 9 | Docs | PASS | [INCREMENT_09_CLOUD.md](reports/INCREMENT_09_CLOUD.md) |
| 10 | Backend unit / integration / SQLite tests | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | PostgreSQL tests + Alembic up / check / down / up | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Migration test from a real v1.0.0 DB | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Backup / restore (PostgreSQL 17) | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | ruff / mypy | PASS + CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Frontend typecheck / ESLint / Vitest / build | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Deploy stack smoke test (Docker, PostgreSQL, Caddy TLS) | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Windows backend tests, sidecar build + smoke | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | `cargo test --locked` | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | `tauri build` NSIS + MSI, portable ZIP, SHA256SUMS | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Install (silent, per-user NSIS) + launch + WebView2 smoke test + sidecar | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | **Upgrade** v1.0.0 → RC (published v1.0.0 setup.exe verified against its release SHA256SUMS; v1.0.0 launche… | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Installed version check (registry DisplayVersion 1.0.0 → `1.1.0-rc.1`) | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | **Uninstall** (silent NSIS uninstaller: program files, uninstall entry, processes gone; user data kept) | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | MSI install / upgrade | NOT TESTED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Database persistence across sidecar restarts | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Sidecar restart / clean shutdown in the desktop app | PARTIAL | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Real user PC (Windows 10/11 install, SmartScreen, WebView2 bootstrap) | NOT TESTED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | **GPU / Liquid Glass / WebGPU** (adapter detection, real rendering, GPU memory, CPU, long session, recovery) | NOT TESTED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Python dependency lock + hash verification | FIXED / CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Frontend / Rust lock files | PASS | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Python dependency audit | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | npm dependency audit | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | MCP server SDK advisories (GHSA-jm63-cq47-j5jp and others) | FIXED (override) / PARTIAL upstream | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Rust dependency audit (RustSec) | OPEN | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | License audit | CI-VERIFIED (inventory) / OWNER DECISION (project license) | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | SBOM | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Python version consistency | PASS | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Release notes EN + FA | FIXED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Installer hashes / SHA256SUMS | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | SBOM | CI-VERIFIED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Known issues | FIXED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Migration notes | FIXED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Installation instructions | FIXED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Backup / restore guide | PASS (Inc 9) | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Security documentation | PASS (Inc 9) | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Code signing | OWNER DECISION | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | License | OWNER DECISION | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Final report | FIXED | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |
| 10 | Independent read-only review (§16) | OPEN | [INCREMENT_10_RELEASE.md](reports/INCREMENT_10_RELEASE.md) |

Counts by first status word: {'PASS': 97, 'CI-VERIFIED': 29, 'NOT TESTED': 13, 'FIXED': 155, 'OPEN': 14, 'OWNER DECISION': 10, 'PARTIAL': 11, 'BLOCKED': 5} total 334

