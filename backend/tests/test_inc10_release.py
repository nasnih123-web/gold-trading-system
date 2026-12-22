"""Increment 10: one release version across backend, frontend, desktop shell and installers; live stays locked."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from app import __version__

REPO = Path(__file__).resolve().parents[2]


def _pep440(semver: str) -> str:
    """1.1.0-rc.1 -> 1.1.0rc1 (the Python packaging spelling of the same pre-release)."""
    m = re.fullmatch(r"(\d+\.\d+\.\d+)(?:-(a|b|rc)\.(\d+))?", semver)
    assert m, f"not a supported version: {semver}"
    return m.group(1) + (f"{m.group(2)}{m.group(3)}" if m.group(2) else "")


def test_release_version_is_the_same_everywhere() -> None:
    v = __version__
    tauri = json.loads((REPO / "desktop/src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
    cargo = tomllib.loads((REPO / "desktop/src-tauri/Cargo.toml").read_text(encoding="utf-8"))
    lock = (REPO / "desktop/src-tauri/Cargo.lock").read_text(encoding="utf-8")
    pyproject = tomllib.loads((REPO / "backend/pyproject.toml").read_text(encoding="utf-8"))
    assert tauri["version"] == v
    assert cargo["package"]["version"] == v
    assert f'name = "{cargo["package"]["name"]}"\nversion = "{v}"' in lock  # cargo test --locked needs the lock in step
    assert pyproject["project"]["version"] == _pep440(v)
    for pkg in ("frontend", "desktop"):
        assert json.loads((REPO / pkg / "package.json").read_text(encoding="utf-8"))["version"] == v
        lockfile = json.loads((REPO / pkg / "package-lock.json").read_text(encoding="utf-8"))
        assert lockfile["version"] == v and lockfile["packages"][""]["version"] == v


def test_msi_version_is_numeric_and_matches_the_release() -> None:
    """WiX/MSI accepts only numeric major.minor.patch[.build]; a pre-release maps to the build field."""
    tauri = json.loads((REPO / "desktop/src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
    core = re.match(r"\d+\.\d+\.\d+", __version__)
    assert core
    if "-" in __version__:
        wix = tauri["bundle"]["windows"]["wix"]["version"]
        parts = wix.split(".")
        assert len(parts) == 4 and all(p.isdigit() for p in parts)
        assert ".".join(parts[:3]) == core.group(0)
        assert int(parts[0]) <= 255 and int(parts[1]) <= 255 and int(parts[2]) <= 65535 and int(parts[3]) <= 65535


def test_changelog_and_release_notes_name_this_version() -> None:
    assert f"## [{__version__}]" in (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    notes = (REPO / "docs/RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert __version__ in notes.splitlines()[0]
    assert "پیش‌انتشار" in notes or "پیش انتشار" in notes  # Persian section present (spec 12.6)


def test_health_reports_the_release_version_and_live_is_locked(client, auth) -> None:  # type: ignore[no-untyped-def]
    h = client.get("/api/v1/health/system", headers=auth).json()
    assert h["version"] == __version__
    assert h["trading"]["locked"] is True  # a release candidate never unlocks live trading
