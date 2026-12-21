# Desktop shell (Tauri 2 + Rust)

- `src-tauri/src/lib.rs` — app setup: single instance, tray (Show/Quit), notifications plugin, IPC commands `backend_config` and `app_info` (no trading commands exist).
- `src-tauri/src/backend.rs` — backend supervisor: per-launch 256-bit token, loopback bind, health polling, restart with backoff (max 5), kill on exit, `CREATE_NO_WINDOW` on Windows.
- `src-tauri/tauri.conf.json` — window 1440×900 (min 1024×700), strict CSP, NSIS + MSI bundles, WebView2 bootstrapper embedded, backend sources bundled as resources.
- `src-tauri/capabilities/default.json` — `core:default` + `notification:default` only.

Run: `../scripts/dev.ps1 -Desktop` · Build installer: `../scripts/build.ps1`.
