# CI runs — Increment 10 (workflow_dispatch on feature/roadmap-completion)

| Run | Head | Jobs | Result |
|---|---|---|---|
| [51179067937](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51179067937) | `20d1db4` (version, locks, audit gates, SBOM/licenses, upgrade/uninstall tests) | backend, frontend, deploy, windows | **all green**. Upgrade test passed but the installed v1.0.0 had not created its owner yet, so it carried only a CI marker + a labelled CI user (2 rows) — judged too weak, test strengthened in `d0733f7` |
| [51181928191](https://github.com/nasnih123-web/gold-trading-system/actions/runs/51181928191) | `d0733f7` (upgrade test seeded with the v1.0.0 fixture DB) | backend, frontend, deploy, windows | **all green** — excerpts in `ci_51181928191_*.txt`, SBOM/license artifacts in `sbom_run51181928191/` |

Commits after `d0733f7`: `113a538` (CI: pip-audit verdict kept in the artifact) and documentation / reports only. The run
on the final head is linked in the pull request description.

## Run 51181928191 excerpts
* backend: `pip install --require-hashes -r requirements-dev.lock`; ruff "All checks passed!"; mypy "no issues found in
  122 source files"; pytest SQLite **446 passed, 52 skipped**; PostgreSQL 17 **52 passed**; Alembic up/check/down/up;
  "BACKUP/RESTORE TEST PASSED" (pg_dump 17.12); pip-audit "No known vulnerabilities found"; licenses: psycopg and
  psycopg-binary 3.3.10 LGPL-3.0-only; CycloneDX `sbom-python.cdx.json` (42 components).
* frontend: npm audit gate "1 advisories, 0 not accepted" (ECharts GHSA-fgmj-fm8m-jvvx ALLOWED with reason, review by
  2027-03-31); vitest **15 files / 85 tests passed**; build; "dist: no MCP server code"; `sbom-npm.cdx.json`;
  Playwright screenshots.
* deploy: postgres, backend, scheduler, caddy Healthy; TLS, redirect, headers, auth, TLS refusal, in-stack
  backup/restore, graceful shutdown — green.
* windows: backend tests **446 passed, 52 skipped** (pip `--require-hashes`); sidecar build + smoke; vitest 85;
  `cargo test --locked` **3 passed**; `tauri build` NSIS + MSI + portable ZIP with SHA256SUMS; Rust licenses (454
  crates, none undeclared) + `sbom-rust.cdx.json` (cargo-cyclonedx 0.5.10); **upgrade**: v1.0.0 setup.exe sha256
  `def2103b…fac23` matches the v1.0.0 release SHA256SUMS → installed 1.0.0 → v1.0.0 created `gts.db` at
  `0005_v1_trading_core` → seeded with the v1.0.0 fixture DB, v1.0.0 restarted on it → marker row → RC installed over it
  (DisplayVersion 1.1.0-rc.1, exe FileVersion 1.1.0-rc.1, one uninstall entry) → "UPGRADE OK: schema
  0013_user_secrets, marker kept, 22 v1.0.0 tables kept all rows (636 rows)"; WebView2 smoke test (sidecar 1 while
  running, 0 after kill); **uninstall**: "UNINSTALL OK: program files, uninstall entry and processes removed", user data
  kept.
