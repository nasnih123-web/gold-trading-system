# Known issues — deferred to the final audit

Owner instruction (2026-12-21): do **not** spend development time fixing these now; keep them recorded so the final
review does not miss them. New issues found in later increments are appended with the increment that found them.
Status values: OPEN (not fixed), NOT TESTED (cannot be verified in the build sandbox), DECISION (waiting on the owner).

| # | Area | Issue | Found | Status |
|---|---|---|---|---|
| 1 | Platform | Windows build, NSIS/MSI installer, WebView2 behaviour and `tauri build` were never run (sandbox is Linux aarch64). | Phase 0 | NOT TESTED |
| 2 | UI / Liquid Glass | `@glass-hq/liquid-glass` WebGPU rendering never ran on a real GPU; only the CSS fallback was exercised (headless adapter = null). | Phase 0 | NOT TESTED |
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
| 14 | Backtest | Account currency conversion is not modelled: tick value must already be in the account currency. | Inc 3 | OPEN |
| 15 | Walk-forward | Each test fold starts from initial capital (folds are independent); combined OOS equity curve is not produced. Folds/min-trades fixed at 4/10 in the UI. | Inc 2 | OPEN |
| 16 | i18n | Backend warnings, reasons and validation messages are English only (rendered with `dir="auto"` in Persian). | Inc 2 | OPEN |
| 17 | Strategies | List is paginated client-side; Strategies "history" modal still uses mock version data; row action column can be clipped at narrow widths. | Inc 1–2 | OPEN |
| 18 | Strategies | A new version keeps the previous version's `source_type` (a Rule Builder edit of a template is still marked TEMPLATE); `Strategy.updated_at` is not bumped by a new version, so list order may not move. | Inc 3 | OPEN |
| 19 | Rule Builder | Cannot edit exit-rule groups (they are preserved untouched) or definitions that mix ALL and ANY entry groups (refused with a message). | Inc 3 | OPEN |
| 20 | Contract specs | Specs are per owner and per symbol only (no per-account / per-broker profiles yet); Iranian instruments have no unit model (gram/mesghal/coin) for sizing. | Inc 3 | OPEN |
| 21 | Contract specs | VERIFIED is an owner self-attestation with a free-text source; nothing cross-checks it against a broker. | Inc 3 | OPEN (by design until a broker is chosen) |
| 22 | Testing | E2E scripts write to the development database (they reset it with `alembic downgrade base` first); no isolated E2E DB. | Inc 1–3 | OPEN |
| 23 | Tooling | Sandbox was reset twice during development (PostgreSQL, Rust toolchain, Playwright re-installed); Rust `cargo test` not re-run after Inc 1. | Inc 1–3 | NOT TESTED |
| 24 | Security | Single local owner (`owner@local.gts`); multi-user auth not implemented beyond the per-launch token. | Inc 1 | OPEN |
| 25 | Owner decisions | Broker and country, Iranian data provider, AI provider/keys, risk policy values, end-user DB distribution, Telegram bot type. | Phase 0 | DECISION |
