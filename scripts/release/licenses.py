"""License inventory for the release (Increment 10, spec 12.5). Prints Markdown; exits 1 on an unknown license.

  python scripts/release/licenses.py python backend/requirements.lock   # installed metadata of the locked packages
  python scripts/release/licenses.py npm frontend/package-lock.json     # production packages only (dev excluded)
  python scripts/release/licenses.py cargo cargo-metadata.json          # output of `cargo metadata --format-version 1`

This lists what the dependencies declare; it is not legal advice. The project's own license is an OWNER DECISION.
"""

from __future__ import annotations

import collections
import json
import re
import sys
from importlib import metadata


def _python(lock: str) -> list[tuple[str, str, str]]:
    names = [m.group(1) for m in re.finditer(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)", open(lock, encoding="utf-8").read(), re.M)]
    rows = []
    for n in names:
        try:
            md = metadata.metadata(n)
        except metadata.PackageNotFoundError:
            rows.append((n, "not installed on this platform", "n/a (platform marker)"))
            continue
        lic = md.get("License-Expression") or ""
        if not lic:
            classifiers = [c.split("::")[-1].strip() for c in md.get_all("Classifier") or [] if c.startswith("License ::")]
            first_line = (md.get("License") or "").strip().splitlines()[:1]
            lic = "; ".join(classifiers) or (first_line[0][:80] if first_line else "")
        rows.append((n, md.get("Version", "?"), lic or "UNKNOWN"))
    return rows


def _npm(lock: str) -> list[tuple[str, str, str]]:
    pk = json.load(open(lock, encoding="utf-8"))["packages"]
    rows = []
    for k, v in pk.items():
        if not k or v.get("dev"):
            continue
        lic = v.get("license", "UNKNOWN")
        rows.append((k.split("node_modules/")[-1], v.get("version", "?"), lic["type"] if isinstance(lic, dict) else lic))
    return rows


def _cargo(meta: str) -> list[tuple[str, str, str]]:
    d = json.load(open(meta, encoding="utf-8-sig"))
    root = {p for p in (d.get("workspace_members") or [])}
    return [(p["name"], p["version"], p.get("license") or ("file: " + p["license_file"] if p.get("license_file") else "UNKNOWN"))
            for p in d["packages"] if p["id"] not in root]


def main() -> int:
    kind, path = sys.argv[1], sys.argv[2]
    rows = sorted({"python": _python, "npm": _npm, "cargo": _cargo}[kind](path), key=lambda r: r[0].lower())
    count = collections.Counter(r[2] for r in rows)
    print(f"# {kind} dependency licenses ({len(rows)} packages, from `{path}`)\n")
    print("| License (as declared) | Packages |\n|---|---|")
    for lic, n in count.most_common():
        print(f"| {lic} | {n} |")
    print("\n| Package | Version | License |\n|---|---|---|")
    for r in rows:
        print(f"| {r[0]} | {r[1]} | {r[2]} |")
    unknown = [r for r in rows if r[2] in ("UNKNOWN", "")]
    if unknown:
        print(f"\n**UNKNOWN license:** {', '.join(r[0] for r in unknown)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
