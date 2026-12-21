# Threat Model (STRIDE-lite) — Phase 0

| # | Threat | Vector | Mitigation (status) |
|---|---|---|---|
| T1 | API key theft | keys in files/logs/DB | Keys only in OS keychain (Phase 1); `.env` git-ignored; `RedactingFilter` masks token/key/password in logs (**implemented + tested**) |
| T2 | Broker credential theft | DB dump | DB stores `credential_ref` only (**schema implemented**) |
| T3 | Unauthorized local access | other local process / browser page calls 127.0.0.1:8765 | per-launch 256-bit token, constant-time compare, CORS allowlist, fail closed when token unset (**implemented + tested**) |
| T4 | Network exposure | backend listening on LAN | settings validator rejects non-loopback in local mode; Docker DB bound to 127.0.0.1 (**implemented + tested**) |
| T5 | Order tampering / unintended trade | UI bug, AI, imported code | no order route exists; `/trading/orders` → 423; static test forbids `import MetaTrader5`/`order_send(` in backend; UI submit disabled (**implemented + tested**) |
| T6 | Malicious strategy code | Pine/MQL5/Python import | parsed as text only, never executed; DLL imports flagged; future execution only of internal DSL in a sandbox (**policy + UI**) |
| T7 | Prompt injection | news/text → AI → action | AI output is a draft; must pass validation; RiskEngine is final; AI not in execution path (**design**) |
| T8 | Fake market data | compromised provider | provider_id + data_quality on every tick; ask≥bid validation; staleness; cross-provider checks in Phase 1 (**partially implemented**) |
| T9 | Webhook attacks (TradingView/Telegram) | forged/replayed requests | HMAC signature + timestamp + nonce, IP allowlist (Phase 2, **design**) |
| T10 | Replay | duplicated order submission | `idempotency_key` unique in DB and contract (**implemented**) |
| T11 | Financial data leak | logs, screenshots, telemetry | no telemetry; masked account numbers; redaction (**implemented**) |
| T12 | Frontend injection | XSS via data | React escaping; Tauri CSP `script-src 'self'`; `freezePrototype`; minimal capabilities (no fs/shell/http plugin) (**configured**) |
| T13 | Unknown order state after disconnect | network loss | `OrderStatus.UNKNOWN` → freeze + reconcile (Phase 3, **contract defined**) |

Residual: the only `dangerouslySetInnerHTML` is the code-editor highlighter; its input is escaped (`&`,`<`) before markup is added.
