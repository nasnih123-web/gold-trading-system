from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, Strategy, StrategyVersion
from app.modules.strategies.rules import TEMPLATES, StrategyDefinition
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/strategies", tags=["strategies"])


class StrategyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    definition: StrategyDefinition
    source_type: Literal["VISUAL", "DSL", "PINE", "MQL5", "NATURAL_LANGUAGE", "AI", "TEMPLATE"] = "DSL"
    source_code: str | None = Field(default=None, max_length=200_000)


class VersionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    definition: StrategyDefinition
    source_code: str | None = Field(default=None, max_length=200_000)
    # Where THIS version came from (KNOWN_ISSUES #18). If omitted: the previous version's type, except TEMPLATE,
    # which becomes DSL - an edited template is no longer the template.
    source_type: Literal["VISUAL", "DSL", "PINE", "MQL5", "NATURAL_LANGUAGE", "AI"] | None = None
    note: str | None = Field(default=None, max_length=500)


def _trace(source_type: str, source_code: str | None) -> dict:
    """Compiler / converter version and source hash recorded with a version (Increment 5 traceability)."""
    import hashlib

    from app.modules.strategy_builder.pine import CONVERTER_VERSION

    return {"compiler_version": CONVERTER_VERSION if source_type == "PINE" else None,
            "source_sha256": hashlib.sha256(source_code.encode("utf-8")).hexdigest() if source_code else None}


def _latest(db: Session, sid: UUID) -> StrategyVersion | None:
    return db.scalar(
        select(StrategyVersion).where(StrategyVersion.strategy_id == sid).order_by(StrategyVersion.version.desc()).limit(1)
    )


def _out(s: Strategy, v: StrategyVersion | None, runs: int = 0) -> dict:
    return {
        "id": str(s.id),
        "name": s.name,
        "status": s.status,
        "archived": s.archived,
        "updated_at": s.updated_at.isoformat(),
        "version": v.version if v else None,
        "version_id": str(v.id) if v else None,
        "source_type": v.source_type if v else None,
        "definition": v.definition if v else None,
        "validation_status": v.validation_status if v else None,
        "execution_mode": v.execution_mode if v else None,
        "backtest_runs": runs,
    }


def _seed_templates(db: Session) -> None:
    owner = get_or_create_owner(db)
    if db.scalar(select(func.count()).select_from(Strategy).where(Strategy.user_id == owner.id)):
        return
    for name, d in TEMPLATES.items():
        s = Strategy(user_id=owner.id, name=name, status="DRAFT")
        db.add(s)
        db.flush()
        db.add(
            StrategyVersion(
                strategy_id=s.id,
                version=1,
                source_type="TEMPLATE",
                definition=StrategyDefinition.model_validate(d).model_dump(mode="json"),
                validation_status="VALID",
                execution_mode="ANALYSIS_ONLY",
            )
        )
    db.commit()


@router.get("")
def list_strategies(include_archived: bool = False, db: Session = Depends(get_session)) -> list[dict]:
    _seed_templates(db)
    from app.models import BacktestRun

    owner = get_or_create_owner(db)
    q = select(Strategy).where(Strategy.user_id == owner.id)
    if not include_archived:
        q = q.where(Strategy.archived.is_(False))
    out = []
    for s in db.scalars(q.order_by(Strategy.updated_at.desc(), Strategy.created_at.desc())):
        v = _latest(db, s.id)
        runs = (
            db.scalar(
                select(func.count())
                .select_from(BacktestRun)
                .join(StrategyVersion, BacktestRun.strategy_version_id == StrategyVersion.id)
                .where(StrategyVersion.strategy_id == s.id)
            )
            or 0
        )
        out.append(_out(s, v, runs))
    return out


@router.get("/templates")
def templates() -> dict:
    return TEMPLATES


@router.post("/validate")
def validate(body: dict) -> dict:
    try:
        StrategyDefinition.model_validate(body)
        return {"valid": True, "errors": []}
    except ValidationError as exc:
        return {"valid": False, "errors": [f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors()]}


class PineIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1, max_length=200_000)


@router.post("/convert/pine")
def convert_pine(body: PineIn) -> dict:
    """Partial Pine v5 -> rule DSL conversion. Static analysis only: the script is never executed."""
    from app.modules.strategy_builder.pine import convert_pine as conv

    return conv(body.source)


@router.post("", status_code=201)
def create(body: StrategyIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    s = Strategy(user_id=owner.id, name=body.name, status="DRAFT")
    db.add(s)
    db.flush()
    v = StrategyVersion(
        strategy_id=s.id,
        version=1,
        source_type=body.source_type,
        source_code=body.source_code,
        definition=body.definition.model_dump(mode="json"),
        validation_status="VALID",
        **_trace(body.source_type, body.source_code),
    )
    db.add(v)
    db.add(
        AuditLog(
            user_id=owner.id,
            category="CONFIG",
            action="strategy.create",
            entity_type="strategy",
            entity_id=str(s.id),
            after={"name": s.name},
        )
    )
    db.commit()
    return _out(s, v)


def _get(db: Session, sid: UUID) -> Strategy:
    owner = get_or_create_owner(db)
    s = db.get(Strategy, sid)
    if s is None or s.user_id != owner.id:
        raise HTTPException(404, "strategy not found")
    return s


@router.get("/{sid}")
def get_one(sid: UUID, db: Session = Depends(get_session)) -> dict:
    s = _get(db, sid)
    versions = db.scalars(
        select(StrategyVersion).where(StrategyVersion.strategy_id == sid).order_by(StrategyVersion.version.desc())
    ).all()
    return _out(s, versions[0] if versions else None) | {
        "versions": [
            {"version": v.version, "id": str(v.id), "created_at": v.created_at.isoformat(), "source_type": v.source_type}
            for v in versions
        ]
    }


@router.get("/{sid}/versions/{version}")
def get_version(sid: UUID, version: int, db: Session = Depends(get_session)) -> dict:
    _get(db, sid)
    v = db.scalar(select(StrategyVersion).where(StrategyVersion.strategy_id == sid, StrategyVersion.version == version))
    if v is None:
        raise HTTPException(404, "version not found")
    return {"id": str(v.id), "version": v.version, "source_type": v.source_type, "created_at": v.created_at.isoformat(),
            "definition": v.definition, "source_code": v.source_code, "validation_status": v.validation_status,
            "execution_mode": v.execution_mode, "compiler_version": v.compiler_version, "source_sha256": v.source_sha256,
            "origin": v.origin}


@router.get("/{sid}/history")
def history(sid: UUID, db: Session = Depends(get_session)) -> list[dict]:
    """Audit trail of the strategy (create, versions, archive) - real records, newest first."""
    from app.models import AuditLog as A

    _get(db, sid)
    rows = db.scalars(select(A).where(A.entity_type == "strategy", A.entity_id == str(sid)).order_by(A.occurred_at.desc()))
    return [{"at": r.occurred_at.isoformat(), "action": r.action, "after": r.after} for r in rows]


@router.post("/{sid}/versions", status_code=201)
def new_version(sid: UUID, body: VersionIn, db: Session = Depends(get_session)) -> dict:
    s = _get(db, sid)
    last = _latest(db, sid)
    inherited = last.source_type if last else "DSL"
    source_type = body.source_type or ("DSL" if inherited == "TEMPLATE" else inherited)
    v = StrategyVersion(
        strategy_id=sid,
        version=(last.version if last else 0) + 1,
        source_type=source_type,
        source_code=body.source_code,
        definition=body.definition.model_dump(mode="json"),
        validation_status="VALID",
        **_trace(source_type, body.source_code),
    )
    db.add(v)
    s.updated_at = utcnow()  # a new version is a change to the strategy: list order follows it
    db.add(
        AuditLog(
            user_id=s.user_id,
            category="CONFIG",
            action="strategy.version",
            entity_type="strategy",
            entity_id=str(sid),
            after={"version": v.version, "source_type": source_type, "note": body.note},
        )
    )
    db.commit()
    return _out(s, v)


@router.post("/{sid}/duplicate", status_code=201)
def duplicate(sid: UUID, db: Session = Depends(get_session)) -> dict:
    s = _get(db, sid)
    last = _latest(db, sid)
    c = Strategy(user_id=s.user_id, name=f"{s.name} (copy)"[:120], status="DRAFT")
    db.add(c)
    db.flush()
    v = StrategyVersion(
        strategy_id=c.id,
        version=1,
        source_type=last.source_type if last else "DSL",
        source_code=last.source_code if last else None,
        definition=last.definition if last else {},
        validation_status=last.validation_status if last else "UNVALIDATED",
    )
    db.add(v)
    db.commit()
    return _out(c, v)


@router.post("/{sid}/archive")
def archive(sid: UUID, archived: bool = True, db: Session = Depends(get_session)) -> dict:
    s = _get(db, sid)
    s.archived = archived
    db.add(
        AuditLog(
            user_id=s.user_id,
            category="CONFIG",
            action="strategy.archive" if archived else "strategy.unarchive",
            entity_type="strategy",
            entity_id=str(sid),
        )
    )
    db.commit()
    return _out(s, _latest(db, sid))
