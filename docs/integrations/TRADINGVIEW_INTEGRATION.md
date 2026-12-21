# TradingView Integration (design only)

- **Pine Script import**: implemented as *static text validation* in the UI (version directive, `strategy()`, unbalanced brackets, `request.security` flagged). Conversion to the internal DSL is Phase 2; full conversion of every script is **not** guaranteed (security calls, arrays, drawing objects, repainting logic may not map).
- **Charts**: the app uses Apache ECharts. TradingView's Charting Library requires an approved licence application; Lightweight Charts is Apache-2.0 but requires attribution. Neither is used in Phase 0.
- **Webhooks/alerts**: require a paid TradingView plan and a publicly reachable HTTPS endpoint (Cloud Mode). Must use HMAC + timestamp + nonce. Not enabled.
- No scraping of TradingView data and no circumvention of its terms. Current terms must be re-checked by the owner before Phase 2.
