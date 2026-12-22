# CI runs — Increments 4 + 5

Workflow `ci` (manual `workflow_dispatch` on `feature/roadmap-completion`; push trigger is main-only).

| Run | Head | Result | Jobs |
|---|---|---|---|
| [51007134025](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51007134025) | `7fef221` (all Inc 4 + 5 code) | **success** | backend ✔ (ruff, mypy, pytest SQLite 361 passed / 40 skipped, Alembic PG 17 upgrade/check/downgrade/upgrade "No new upgrade operations detected", pytest PostgreSQL 40 passed) · frontend ✔ (typecheck, eslint, vitest 9 files / 71 tests, build, Playwright 40 screenshots with live backend) · windows ✔ (backend pytest on Windows 361 passed / 40 skipped, PyInstaller sidecar + smoke, vitest 71, cargo test, tauri build NSIS + MSI, portable ZIP, silent install + WebView2 smoke test) |

Job ids: backend 157474032638, frontend 157474033161, windows 157474033136.
