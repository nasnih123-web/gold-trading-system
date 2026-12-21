# Deployment Architecture

## Local Windows Mode (Phase 0 target)
- Tauri installer (NSIS/MSI, unsigned in Phase 0, WebView2 bootstrapper embedded).
- Backend source is bundled as a resource; the shell runs it with `backend/.venv` Python if present, else system `python`.
- **Known limitation:** end users currently need Python 3.11+ installed. Phase 1 proposal: ship the backend as a PyInstaller sidecar (`externalBin`) so no Python install is needed.
- Backend binds 127.0.0.1 only; settings validator refuses non-loopback in local mode.
- Database: Docker Compose for development (loopback-bound). For end users, Phase 1 will choose between a bundled portable PostgreSQL or a native installer; Docker is not required to run the UI.

## Cloud Mode (designed, not enabled)
- Backend on a Linux VPS behind Caddy/Nginx with TLS; `GTS_DEPLOYMENT_MODE=cloud`; real user auth (OIDC or password+TOTP) replaces the local token.
- MT5 connector on a **Windows** VPS (official MetaTrader5 Python package requires Windows + terminal), talking to the backend over mTLS/WireGuard.
- The web panel only works while that backend runs — a home PC that is switched off cannot be controlled remotely.

No VPS has been purchased; nothing is exposed to the internet.
