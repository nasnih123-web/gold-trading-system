"""Interface for the audit module. Audit trail of security/config/trading events."""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class AuditSink(Protocol):
    def record(self, category: str, action: str, **data: object) -> None: ...
