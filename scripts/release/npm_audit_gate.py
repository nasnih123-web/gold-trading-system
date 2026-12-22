"""Fail on any npm advisory for production dependencies unless it is listed, with a reason, in npm-audit-exceptions.json.

  cd frontend && npm audit --omit=dev --json > audit.json ; python ../scripts/release/npm_audit_gate.py audit.json

Each exception names the GHSA id, the package, why the shipped app is not exposed, a review date and the owner's
recorded approval (`owner_approved_by`, `owner_approved_at`). A new advisory, an exception whose review date has passed,
or an exception the owner has not approved (an agent may propose one, but only the owner can accept a risk) fails
the gate and is reported as PENDING OWNER DECISION.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent


def main() -> int:
    report = json.load(open(sys.argv[1], encoding="utf-8"))
    exceptions = {e["ghsa"]: e for e in json.load(open(HERE / "npm-audit-exceptions.json", encoding="utf-8"))["exceptions"]}
    today = dt.date.today()
    found: list[tuple[str, str, str]] = []
    for name, v in (report.get("vulnerabilities") or {}).items():
        for via in v.get("via", []):
            if isinstance(via, dict):
                ghsa = via.get("url", "").rsplit("/", 1)[-1]
                found.append((ghsa, name, via.get("severity", "?")))
    bad = []
    for ghsa, name, sev in sorted(set(found)):
        e = exceptions.get(ghsa)
        approved = bool(e and e.get("owner_approved_by") and e.get("owner_approved_at"))
        if e and approved and e["package"] == name and dt.date.fromisoformat(e["review_by"]) >= today:
            print(f"ALLOWED  {ghsa} {name} ({sev}) - owner-approved {e['owner_approved_at']}: {e['reason']}")
        else:
            bad.append((ghsa, name, sev))
            why = ("PENDING OWNER DECISION (proposed exception, not approved by the owner)" if e and not approved
                   else "exception expired" if e else "no exception")
            print(f"FAIL     {ghsa} {name} ({sev}) - {why}")
    print(f"{len(set(found))} advisories, {len(bad)} not accepted")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
