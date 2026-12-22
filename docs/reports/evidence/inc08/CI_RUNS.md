# CI runs — Increments 8 + 9 (workflow_dispatch on feature/roadmap-completion)

| Run | Head | Jobs | Result |
|---|---|---|---|
| [51020496231](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51020496231) | `df7743a` (Increment 8 code + UI) | backend (ruff, mypy, pytest SQLite, Alembic up/check/down/up + pytest on PostgreSQL 17), frontend, windows | **all green** |
| [51024954624](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51024954624) | `f645ac4` | first run with the new `deploy` job | deploy **failed** (cloud config correctly refused the loopback CORS origin `https://localhost`); run cancelled by the next dispatch |
| [51025565460](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51025565460) | `eea1680` (Increment 9 code, deployment, docs, XSS fix, CI fix) | backend, frontend, **deploy**, windows | **all green** |

Commits after `eea1680` change only reports, evidence and KNOWN_ISSUES (no code).

## Run 51025565460 excerpts

* backend: `ruff` "All checks passed!"; pytest SQLite **441 passed, 51 skipped**; pytest PostgreSQL 17 **51 passed**;
  backup/restore test with `pg_dump (PostgreSQL) 17.12`: users 1=1, audit_logs 2=2, app_settings 1=1, alembic_version
  1=1, refusal without `--yes` and of a corrupted dump, audit trigger present after restore — "BACKUP/RESTORE TEST PASSED".
* frontend: typecheck, eslint, vitest **14 files / 83 tests passed**, production build, Playwright screenshots.
* deploy: postgres, backend, scheduler, caddy **Healthy**; `https://gts.test/api/v1/health/ready` →
  `{"status":"ready","schema":"0013_user_secrets"}` (HTTP/2 200); `http://` → 308; HSTS, `content-security-policy:
  default-src 'none'` (API) and `default-src 'self'` (web panel), `X-Frame-Options: DENY`; `/strategies` without a
  session → 401, with `X-GTS-Token` → 401; plain HTTP to the backend container → "plain HTTP refused: 400
  TLS_REQUIRED"; container user `uid=10001(gts)`; memory limit set and read-only root FS; in-stack `pg_dump` (sha256
  `67c74e8d…ad6b`) restored into `gts_restore`: "source=0013_user_secrets restored=0013_user_secrets"; `docker compose
  stop` → backend and scheduler exit code 0, "Application shutdown complete."
* windows: backend tests on Windows, PyInstaller sidecar (now with argon2-cffi + cryptography) smoke test (migrate,
  serve, 401 without token), cargo test, `tauri build` NSIS + MSI, portable ZIP, silent install + WebView2 smoke test —
  green.
