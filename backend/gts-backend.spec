# PyInstaller spec for the backend sidecar (onedir, no console window).
# Build:  cd backend && pyinstaller --noconfirm gts-backend.spec   ->  dist/gts-backend/gts-backend(.exe)
# onedir is used instead of onefile so the backend starts in ~1-2 s (onefile unpacks NumPy/Pandas on every launch).
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

hidden = (
    collect_submodules("app")
    + collect_submodules("uvicorn")
    + collect_submodules("alembic")
    + collect_submodules("keyring")
    + ["win32ctypes.core", "win32ctypes.pywin32", "tzdata"]
    + ["sqlalchemy.dialects.sqlite", "sqlalchemy.dialects.postgresql", "logging.config", "logging.handlers"]
)

a = Analysis(
    ["gts_server.py"],
    pathex=["."],
    binaries=[],
    datas=[("alembic", "alembic"), ("alembic.ini", ".")] + collect_data_files("tzdata"),
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "IPython", "pytest", "mypy", "ruff"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="gts-backend",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="gts-backend")
