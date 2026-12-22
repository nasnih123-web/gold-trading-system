"""Append-only audit log (roadmap 10.2 audit trail, 11.2 "audit log must not be deleted or altered").

Two layers:
* ORM layer (this module): any UPDATE or DELETE of an AuditLog row through SQLAlchemy - unit of work or bulk
  query - raises AuditLogImmutable. Installed at import of app.models (see app/models/__init__.py).
* Database layer (migration 0012): triggers on audit_logs refuse UPDATE and DELETE on PostgreSQL and SQLite, so even
  raw SQL from the application connection cannot alter the trail.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import ORMExecuteState, Session

_installed = False


class AuditLogImmutable(RuntimeError):
    pass


def _check_flush(session: Session, flush_context: Any, instances: Any) -> None:
    from app.models import AuditLog

    for obj in list(session.dirty) + list(session.deleted):
        if isinstance(obj, AuditLog) and (obj in session.deleted or session.is_modified(obj, include_collections=False)):
            raise AuditLogImmutable("audit_logs is append-only: rows cannot be updated or deleted")


def _check_bulk(state: ORMExecuteState) -> None:
    if not (state.is_update or state.is_delete):
        return
    from app.models import AuditLog

    for m in state.all_mappers:
        if m.class_ is AuditLog:
            raise AuditLogImmutable("audit_logs is append-only: bulk UPDATE/DELETE refused")


def install() -> None:
    global _installed
    if _installed:
        return
    event.listen(Session, "before_flush", _check_flush)
    event.listen(Session, "do_orm_execute", _check_bulk)
    _installed = True


def installed() -> bool:
    return _installed
