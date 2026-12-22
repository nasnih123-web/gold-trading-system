"""Review finding B2: an npm advisory exception only counts when the OWNER approved it; a proposed (agent-written)
exception keeps the gate red and is reported as PENDING OWNER DECISION. The fixed echarts (>= 6.1.0) needs none."""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
GATE = ROOT / "scripts" / "release" / "npm_audit_gate.py"
ADVISORY = {"vulnerabilities": {"echarts": {"via": [{"url": "https://github.com/advisories/GHSA-fgmj-fm8m-jvvx",
                                                     "severity": "moderate"}]}}}


def _gate(tmp_path: pathlib.Path, exceptions: list[dict], monkeypatch, capsys) -> tuple[int, str]:  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("npm_audit_gate", GATE)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    (tmp_path / "npm-audit-exceptions.json").write_text(json.dumps({"exceptions": exceptions}), encoding="utf-8")
    (tmp_path / "audit.json").write_text(json.dumps(ADVISORY), encoding="utf-8")
    monkeypatch.setattr(mod, "HERE", tmp_path)
    monkeypatch.setattr(sys, "argv", ["gate", str(tmp_path / "audit.json")])
    rc = mod.main()
    return rc, capsys.readouterr().out


BASE = {"ghsa": "GHSA-fgmj-fm8m-jvvx", "package": "echarts", "reason": "not exposed", "review_by": "2999-01-01"}


@pytest.mark.parametrize("extra", [{}, {"owner_approved_by": "agent"}, {"owner_approved_at": "2026-12-23"}])
def test_unapproved_exception_keeps_gate_red(tmp_path, monkeypatch, capsys, extra) -> None:  # type: ignore[no-untyped-def]
    rc, out = _gate(tmp_path, [BASE | extra], monkeypatch, capsys)
    assert rc == 1 and "PENDING OWNER DECISION" in out


def test_owner_approved_exception_is_allowed_until_review_date(tmp_path, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    ok = BASE | {"owner_approved_by": "owner", "owner_approved_at": "2026-12-23"}
    assert _gate(tmp_path, [ok], monkeypatch, capsys)[0] == 0
    assert _gate(tmp_path, [ok | {"review_by": "2000-01-01"}], monkeypatch, capsys)[0] == 1


def test_shipped_exception_list_is_empty_and_echarts_is_fixed() -> None:
    assert json.loads((ROOT / "scripts/release/npm-audit-exceptions.json").read_text(encoding="utf-8"))["exceptions"] == []
    pkg = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))
    major, minor = (int(x) for x in pkg["dependencies"]["echarts"].lstrip("^~").split(".")[:2])
    assert (major, minor) >= (6, 1)
