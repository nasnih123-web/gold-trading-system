# Known issues — deferred to the final audit

Owner instruction (2026-12-21): do **not** spend development time fixing these now; keep them recorded so the final
review does not miss them. New issues found in later increments are appended with the increment that found them.
Owner-flagged on 2026-12-21 for the final audit (must stay listed): #14 currency conversion, #21 USER_VERIFIED vs provider
verification, #19 editing exit rules, #18 source_type / updated_at on new versions, #20 per-broker/per-account contract
profiles, #26 look-ahead test coverage, #1 + #23 Rust / real Tauri on Windows, #2 GPU / Liquid Glass on WebView2.

Status values: OPEN (not fixed), NOT TESTED (cannot be verified in the build sandbox), DECISION (waiting on the owner).

| # | Area | Issue | Found | Status |
|---|---|---|---|---|
| 1 | Platform | **Owner-flagged:** Windows build, NSIS/MSI installer, WebView2 behaviour and `tauri build` were never run (sandbox is Linux aarch64). | Phase 0 | NOT TESTED |
| 2 | UI / Liquid Glass | **Owner-flagged:** no practical confirmation of GPU rendering (WebGPU, and any WebGL path) or Liquid Glass inside WebView2 on Windows; `@glass-hq/liquid-glass` never ran on a real GPU; only the CSS fallback was exercised (headless adapter = null). | Phase 0 | NOT TESTED |
| 3 | Design | Light-theme gold/teal/warn were darkened to pass WCAG AA (`#986B3B→#86692E`, `#238F88→#1E7F79`, `#A86A12→#965E0F`); owner has not approved. | Phase 0 | DECISION |
| 4 | Database | Migration `0001_initial` is a frozen `create_all` snapshot of the 10 Phase 0 tables, not explicit DDL (0002, 0003 are explicit). | Phase 0 / Inc 1 | OPEN |
| 5 | Config | `.env.example` dev token is a placeholder; per-launch token generation on Windows not verified. | Phase 0 | NOT TESTED |
| 6 | Frontend | Settings and Accounts pages still use FutureButtons (non-functional placeholders, labelled). | Phase 0 | OPEN |
| 7 | Frontend | Several pages (Dashboard, Markets, Trades, Funds, News, AI) still show labelled DEMO/mock data. | Phase 0 | OPEN |
| 8 | Strategy Builder | Flow canvas (node graph) is a labelled preview; it does not compile to rules. Code Editor (Pine/MQL5/DSL) does static text checks only and does not convert or save. Natural-language tab has no AI provider. | Inc 1–2 | OPEN |
| 9 | Risk | "Consecutive-loss threshold" field on the Risk page is not persisted (no DB column); input disabled and marked Phase 2. | Inc 1 | OPEN |
| 10 | Backtest | Net profit can be below −capital because a stop can gap past zero equity; no broker stop-out / negative-balance model. Drawdown is floored at 100%. | Inc 1 | OPEN |
| 11 | Backtest | Monte Carlo reshuffles trade order only (assumes independent trades; ignores serial correlation and position-size path dependence under % risk sizing). | Inc 1 | OPEN |
| 12 | Backtest | Only one position at a time; no partial closes, trailing stops, pyramiding or time-based exits. | Inc 1 | OPEN |
| 13 | Backtest | Spread is constant per run (no time-of-day / news widening); swap/overnight financing not modelled. | Inc 1 | OPEN |
| 14 | Backtest / sizing | No currency conversion between tick value, quote currency and account currency: tick value must already be in the account currency. **Owner rule (2026-12-21): until this is solved, any calculation involving different currencies must not receive final approval.** | Inc 3 | OPEN — owner-flagged |
| 15 | Walk-forward | Each test fold starts from initial capital (folds are independent); combined OOS equity curve is not produced. Folds/min-trades fixed at 4/10 in the UI. | Inc 2 | OPEN |
| 16 | i18n | Backend warnings, reasons and validation messages are English only (rendered with `dir="auto"` in Persian). | Inc 2 | OPEN |
| 17 | Strategies | List is paginated client-side; Strategies "history" modal still uses mock version data; row action column can be clipped at narrow widths. | Inc 1–2 | OPEN |
| 18 | Strategies | **Owner-flagged:** a new version keeps the previous version's `source_type` (a Rule Builder edit of a template is still marked TEMPLATE); `Strategy.updated_at` is not bumped by a new version, so list order may not move. | Inc 3 | OPEN |
| 19 | Rule Builder | **Owner-flagged:** cannot edit exit-rule groups (they are preserved untouched) or definitions that mix ALL and ANY entry groups (refused with a message). | Inc 3 | OPEN |
| 20 | Contract specs | **Owner-flagged:** specs are per owner and per symbol only (no per-account / per-broker profiles yet); Iranian instruments have no unit model (gram/mesghal/coin) for sizing. | Inc 3 | OPEN |
| 21 | Contract specs / data | **Owner-flagged:** VERIFIED (contract specs) and REAL (datasets) are owner self-attestations. They must be split into USER_VERIFIED vs. independently PROVIDER_VERIFIED states; today nothing cross-checks them against a broker or data provider. | Inc 3–4 | OPEN |
| 22 | Testing | E2E scripts write to the development database (they reset it with `alembic downgrade base` first); no isolated E2E DB. | Inc 1–3 | OPEN |
| 23 | Tooling | **Owner-flagged:** Rust `cargo test` and a real Tauri run on Windows were not executed. Sandbox was reset twice during development (PostgreSQL, Rust toolchain, Playwright re-installed); Rust `cargo test` not re-run after Inc 1. | Inc 1–3 | NOT TESTED |
| 24 | Security | Single local owner (`owner@local.gts`); multi-user auth not implemented beyond the per-launch token. | Inc 1 | OPEN |
| 25 | Owner decisions | Broker and country, Iranian data provider, AI provider/keys, risk policy values, end-user DB distribution, Telegram bot type. | Phase 0 | DECISION |
| 26 | Testing | **Owner-flagged:** look-ahead tests cover only the three built-in templates (EMA cross, RSI mean reversion, Donchian) on DEMO data; user-built definitions, other indicator combinations and walk-forward warm-up are not covered by a generic property test. | Inc 3 | OPEN |
| 27 | Metrics | Sharpe ratio uses arithmetic per-bar equity returns; on very volatile or ruined paths it can be positive while the account loses money (seen on DEMO: 7 trades, 0 % win rate, Sharpe 1.18). Not meaningful after equity reaches zero. | Inc 4 | OPEN |
| 28 | Data store | CSV timestamps are taken as UTC; there is no option to convert from a broker's server time zone on import. | Inc 4 | OPEN |
| 29 | Data store | Import is one request (≤ 30 MB / 200,000 rows), no streaming or chunking; candles are one row per bar without partitioning or compression. | Inc 4 | OPEN |
| 30 | Reproducibility | Runs saved before Increment 4 have no stored engine config and return NOT_REPRODUCIBLE. A changed ENGINE_VERSION is reported but does not block a reproduce. Verified on PostgreSQL 17 and SQLite only. | Inc 4 | OPEN |
| 31 | Reproducibility | Walk-forward results are hashed in the response but not stored, so they cannot be re-verified later from storage. | Inc 4 | OPEN |
| 32 | Data store | Datasets for Iranian instruments are accepted but have no unit model (see #20); deleting an unused dataset is a hard delete (audited). | Inc 4 | OPEN |
