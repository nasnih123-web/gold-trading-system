# Security Baseline

1. No secrets in git. `.env` ignored; `.env.example` contains placeholders only. `setup.ps1` generates a random dev token.
2. Local API: 127.0.0.1 only, `X-GTS-Token` required, fail closed.
3. Tauri: CSP without `unsafe-eval`, `freezePrototype: true`, capabilities = `core:default` + `notification:default` only. IPC surface = `backend_config`, `app_info`.
4. No code path for orders, deposits or withdrawals.
5. Imported code never executed.
6. AI cannot override risk; risk config starts empty and disabled.
7. Logging redacts secrets.
8. Dependencies: MIT/Apache/OFL/BSD only (see Phase 0 report). Pin `@glass-hq/liquid-glass` exactly because it is pre-1.0.
9. Installers are unsigned in Phase 0 — Windows SmartScreen will warn. Code signing is a Phase 3 purchase decision for the owner.

## Sensitive settings
| Variable | Meaning |
|---|---|
| GTS_LOCAL_API_TOKEN | per-launch token (desktop generates it) |
| GTS_API_HOST | must be loopback in local mode |
| GTS_DATABASE_URL | dev DB credentials (local only) |
| GTS_TRADING_ENABLED | validator rejects `true` in Phase 0 |
| GTS_OPENROUTER_API_KEY / GTS_GROQ_API_KEY / GTS_TELEGRAM_BOT_TOKEN | leave empty; Phase 1 moves them to Windows Credential Manager |
