# CI runs (GitHub Actions, workflow_dispatch on feature/roadmap-completion)

| Run | Head | backend (ruff, mypy, pytest SQLite, alembic upgrade + pytest -m postgres) | frontend (typecheck, lint, vitest, build) | windows (PyInstaller, Tauri build, installer smoke test) |
|---|---|---|---|---|
| [51013218078](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51013218078) | `6ae79cd` (Increment 6 complete) | success | success | success |
| [51015080387](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51015080387) | `36d8013` (Increments 6 + 7 complete) | success — SQLite: 393 passed, 49 skipped; PostgreSQL: 49 passed | success — 11 files, 76 tests passed | success |

The `release` job is skipped on this branch by design (no tag / release without owner approval).
The commit after `36d8013` only adds this file and SHA256SUMS.txt (documentation).
