"""Entry point of the packaged backend sidecar (PyInstaller) and of `python gts_server.py`.

Responsibilities (desktop Local Mode):
* choose the data directory (GTS_DATA_DIR, set by the Tauri shell to the per-user app-data dir);
* default the database to SQLite inside that directory when GTS_DATABASE_URL is not set;
* apply Alembic migrations up to head before serving (idempotent);
* serve the FastAPI app on loopback only, port from GTS_API_PORT (the shell picks a free port per launch).

The per-launch API token arrives in GTS_LOCAL_API_TOKEN from the shell; this script never invents one
(the API fails closed without it).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _bundle_root() -> Path:
    # PyInstaller onedir: data files live under sys._MEIPASS; from source: this file's directory.
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def default_data_dir() -> Path:
    if os.environ.get("GTS_DATA_DIR"):
        return Path(os.environ["GTS_DATA_DIR"])
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        return Path(os.environ["APPDATA"]) / "dev.goldtradingsystem.desktop"
    return Path.home() / ".local" / "share" / "gold-trading-system"


def prepare_environment() -> Path:
    data_dir = default_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("GTS_DATA_DIR", str(data_dir))
    if not os.environ.get("GTS_DATABASE_URL"):
        os.environ["GTS_DATABASE_URL"] = "sqlite+pysqlite:///" + (data_dir / "gts.db").as_posix()
    os.environ.setdefault("GTS_ENV", "production")
    os.environ.setdefault("GTS_DEPLOYMENT_MODE", "local")
    os.environ.setdefault("GTS_API_HOST", "127.0.0.1")
    return data_dir


def migrate() -> None:
    from alembic import command
    from alembic.config import Config

    root = _bundle_root()
    cfg = Config()
    cfg.set_main_option("script_location", str(root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", os.environ["GTS_DATABASE_URL"])
    command.upgrade(cfg, "head")


def _parent_alive(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes

        synchronize, wait_timeout = 0x00100000, 0x00000102
        k32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        h = k32.OpenProcess(synchronize, False, pid)
        if not h:
            return False
        try:
            return bool(k32.WaitForSingleObject(h, 0) == wait_timeout)
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def start_parent_watchdog() -> None:
    """Exit when the desktop shell that started us is gone (crash, kill), so no orphan server keeps listening."""
    raw = os.environ.get("GTS_PARENT_PID")
    if not raw or not raw.isdigit():
        return
    import threading
    import time

    pid = int(raw)

    def watch() -> None:
        while True:
            time.sleep(2)
            if not _parent_alive(pid):
                os._exit(0)

    threading.Thread(target=watch, name="parent-watchdog", daemon=True).start()


def _arg(name: str) -> str | None:
    if name in sys.argv:
        i = sys.argv.index(name)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
    return None


def main() -> int:
    """Flags: --migrate-only | --set-owner-password (reads GTS_OWNER_PASSWORD or stdin) |
    --web <frontend/dist>: web panel mode (local users login, serves the UI from the API process)."""
    web_dist = _arg("--web")
    if web_dist is not None:
        os.environ["GTS_AUTH_MODE"] = "users"
        os.environ["GTS_SERVE_UI"] = "true"
        os.environ["GTS_UI_DIST"] = web_dist or str(Path(__file__).resolve().parents[1] / "frontend" / "dist")
        if not os.environ.get("GTS_LOCAL_API_TOKEN"):
            import secrets

            os.environ["GTS_LOCAL_API_TOKEN"] = secrets.token_hex(32)  # admin token stays on this machine (not printed)
    prepare_environment()
    if "--migrate-only" in sys.argv:
        migrate()
        return 0
    if "--set-owner-password" in sys.argv:
        migrate()
        pw = os.environ.get("GTS_OWNER_PASSWORD") or sys.stdin.readline().strip()
        if len(pw) < 10:
            print("password must be at least 10 characters", file=sys.stderr)  # noqa: T201
            return 2
        from sqlalchemy.orm import sessionmaker

        from app.api.routes.auth import set_owner_password
        from app.database.session import get_engine

        with sessionmaker(bind=get_engine())() as db:
            u = set_owner_password(db, pw)
            print(f"owner password set for {u.email}")  # noqa: T201
        return 0
    start_parent_watchdog()
    migrate()
    import uvicorn

    from app.core.config import get_settings
    from app.main import app

    s = get_settings()
    # log_config=None: uvicorn's default config uses isatty() on stdout, which is None in a windowless process.
    uvicorn.run(app, host=s.api_host, port=s.api_port, log_config=None, access_log=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
