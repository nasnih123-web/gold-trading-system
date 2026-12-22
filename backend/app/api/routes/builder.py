"""Strategy Builder: flow-canvas graphs (versioned), the graph compiler, MQL5 static analysis and the NL drafter.

Nothing here executes user code or places orders. Published graphs become ordinary StrategyVersions (DRAFT,
ANALYSIS_ONLY) that record the compiler version and the source hash.
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, RiskConfiguration, Strategy, StrategyGraph, StrategyVersion
from app.modules.strategy_builder import graph as G
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/strategy-builder", tags=["strategy-builder"])
MAX_GRAPH_BYTES = 400_000


def confirmed_policy(db: Session, user_id: UUID) -> dict[str, Any] | None:
    r = db.scalar(select(RiskConfiguration).where(RiskConfiguration.user_id == user_id, RiskConfiguration.account_id.is_(None)))
    if r is None or r.confirmed_by_owner_at is None:
        return None
    return {"risk_per_trade": float(r.risk_per_trade) if r.risk_per_trade is not None else None,
            "maximum_positions": r.maximum_positions}


def _size_ok(graph: Any) -> None:
    if len(json.dumps(graph, default=str)) > MAX_GRAPH_BYTES:
        raise HTTPException(413, f"graph larger than {MAX_GRAPH_BYTES} bytes")


@router.get("/node-types")
def node_types() -> dict:
    return {"compiler_version": G.COMPILER_VERSION, "max_nodes": G.MAX_NODES, "max_edges": G.MAX_EDGES,
            "types": {k: {"inputs": s.inputs, "output": s.output, "role": s.role, "params": s.params.model_json_schema()}
                      for k, s in G.NODE_SPECS.items()}}


class CompileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    graph: Any


@router.post("/graphs/compile")
def compile_only(body: CompileIn, db: Session = Depends(get_session)) -> dict:
    _size_ok(body.graph)
    owner = get_or_create_owner(db)
    return G.compile_graph(body.graph, confirmed_policy(db, owner.id))


class SaveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    graph: Any
    graph_key: UUID | None = None
    note: str | None = Field(default=None, max_length=500)


def _gout(g: StrategyGraph, full: bool = False) -> dict:
    d = {"id": str(g.id), "graph_key": str(g.graph_key), "version": g.version, "name": g.name,
         "graph_sha256": g.graph_sha256, "compiler_version": g.compiler_version, "compile_status": g.compile_status,
         "compile_errors": g.compile_errors, "strategy_version_id": str(g.strategy_version_id) if g.strategy_version_id else None,
         "note": g.note, "created_at": g.created_at.isoformat()}
    if full:
        d["graph"] = g.graph
    return d


@router.post("/graphs", status_code=201)
def save_graph(body: SaveIn, db: Session = Depends(get_session)) -> dict:
    """Every save is a NEW immutable version (even when it does not compile - the errors are stored with it)."""
    _size_ok(body.graph)
    owner = get_or_create_owner(db)
    res = G.compile_graph(body.graph, confirmed_policy(db, owner.id))
    if res["graph_sha256"] is None:
        raise HTTPException(422, {"message": "graph does not match the schema", "errors": res["errors"]})
    key = body.graph_key or uuid4()
    if body.graph_key is not None:
        first = db.scalar(select(StrategyGraph).where(StrategyGraph.graph_key == key).limit(1))
        if first is None or first.user_id != owner.id:
            raise HTTPException(404, "graph not found")
    last = db.scalar(select(func.max(StrategyGraph.version)).where(StrategyGraph.graph_key == key)) or 0
    g = StrategyGraph(user_id=owner.id, graph_key=key, version=last + 1, name=body.name, graph=body.graph,
                      graph_sha256=res["graph_sha256"], compiler_version=G.COMPILER_VERSION,
                      compile_status="OK" if res["ok"] else "ERROR", compile_errors=res["errors"], note=body.note)
    db.add(g)
    db.add(AuditLog(user_id=owner.id, category="CONFIG", action="strategy_graph.save", entity_type="strategy_graph",
                    entity_id=str(key), after={"version": g.version, "compile_status": g.compile_status}))
    db.commit()
    return _gout(g) | {"compile": res}


@router.get("/graphs")
def list_graphs(db: Session = Depends(get_session)) -> list[dict]:
    owner = get_or_create_owner(db)
    rows = db.scalars(select(StrategyGraph).where(StrategyGraph.user_id == owner.id)
                      .order_by(StrategyGraph.graph_key, StrategyGraph.version.desc())).all()
    latest: dict[UUID, StrategyGraph] = {}
    for r in rows:
        latest.setdefault(r.graph_key, r)
    return sorted((_gout(g) for g in latest.values()), key=lambda d: d["created_at"], reverse=True)


def _versions(db: Session, key: UUID) -> list[StrategyGraph]:
    owner = get_or_create_owner(db)
    rows = db.scalars(select(StrategyGraph).where(StrategyGraph.graph_key == key, StrategyGraph.user_id == owner.id)
                      .order_by(StrategyGraph.version.desc())).all()
    if not rows:
        raise HTTPException(404, "graph not found")
    return list(rows)


@router.get("/graphs/{key}")
def graph_versions(key: UUID, db: Session = Depends(get_session)) -> list[dict]:
    return [_gout(g) for g in _versions(db, key)]


@router.get("/graphs/{key}/versions/{version}")
def graph_version(key: UUID, version: int, db: Session = Depends(get_session)) -> dict:
    for g in _versions(db, key):
        if g.version == version:
            return _gout(g, full=True)
    raise HTTPException(404, "version not found")


class PublishIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy_id: UUID | None = None
    name: str | None = Field(default=None, max_length=120)


@router.post("/graphs/{key}/versions/{version}/publish", status_code=201)
def publish(key: UUID, version: int, body: PublishIn, db: Session = Depends(get_session)) -> dict:
    """Compile a stored graph version again and save the result as a StrategyVersion (source VISUAL, DRAFT)."""
    g = next((x for x in _versions(db, key) if x.version == version), None)
    if g is None:
        raise HTTPException(404, "version not found")
    owner = get_or_create_owner(db)
    res = G.compile_graph(g.graph, confirmed_policy(db, owner.id))
    if not res["ok"]:
        raise HTTPException(422, {"message": "graph does not compile", "errors": res["errors"]})
    if body.strategy_id:
        s = db.get(Strategy, body.strategy_id)
        if s is None or s.user_id != owner.id:
            raise HTTPException(404, "strategy not found")
    else:
        s = Strategy(user_id=owner.id, name=(body.name or g.name)[:120], status="DRAFT")
        db.add(s)
        db.flush()
    last = db.scalar(select(func.max(StrategyVersion.version)).where(StrategyVersion.strategy_id == s.id)) or 0
    canon = json.dumps(G.canonical(G.GraphIn.model_validate(g.graph)), sort_keys=True, separators=(",", ":"))
    v = StrategyVersion(strategy_id=s.id, version=last + 1, source_type="VISUAL", source_code=canon,
                        definition=res["definition"], validation_status="VALID", execution_mode="ANALYSIS_ONLY",
                        compiler_version=G.COMPILER_VERSION, source_sha256=res["graph_sha256"],
                        origin={"graph_key": str(key), "graph_version": version, "definition_sha256": res["definition_sha256"],
                                "risk_constraints": res["risk_constraints"], "warnings": res["warnings"]})
    db.add(v)
    db.flush()
    if g.strategy_version_id is None:
        g.strategy_version_id = v.id
    s.updated_at = utcnow()
    db.add(AuditLog(user_id=owner.id, category="CONFIG", action="strategy.version", entity_type="strategy",
                    entity_id=str(s.id), after={"version": v.version, "source_type": "VISUAL", "graph_key": str(key),
                                                "graph_version": version, "compiler_version": G.COMPILER_VERSION}))
    db.commit()
    return {"strategy_id": str(s.id), "strategy_version_id": str(v.id), "version": v.version, "compile": res}


class SourceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1, max_length=200_000)


@router.post("/mql5/analyze")
def mql5_analyze(body: SourceIn) -> dict:
    """Static text analysis only: the MQL5 source is never compiled or executed."""
    from app.modules.strategy_builder.mql5 import analyze_mql5

    return analyze_mql5(body.source)


class NlIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=4000)
    save: bool = False
    name: str = Field(default="AI draft", min_length=1, max_length=120)


@router.post("/nl/draft")
def nl_draft(body: NlIn, db: Session = Depends(get_session)) -> dict:
    from app.api.routes.ai import _order
    from app.modules.ai import gateway as AI
    from app.modules.strategy_builder import nl

    owner = get_or_create_owner(db)
    try:
        comp = AI.complete(nl.build_messages(body.text), _order(db, None, None))
    except AI.AIError as exc:
        raise HTTPException(409 if exc.status == "NOT_CONFIGURED" else 502, f"{exc.status}: {exc}") from exc
    try:
        raw = nl.extract_json(comp.content)
    except ValueError as exc:
        res: dict[str, Any] = {"valid": False, "definition": None, "errors": [str(exc)], "removed_fields": [], "status": "DRAFT",
               "executed": False, "review_required": True, "builder_version": nl.NL_BUILDER_VERSION}
    else:
        res = nl.sanitize_and_validate(raw)
    res |= {"provider": comp.provider, "model": comp.model, "saved": None,
            "disclaimer": "AI draft - validated by the backend, never executed; review before backtesting."}
    if body.save and res["valid"]:
        s = Strategy(user_id=owner.id, name=body.name, status="DRAFT")
        db.add(s)
        db.flush()
        v = StrategyVersion(strategy_id=s.id, version=1, source_type="NATURAL_LANGUAGE", source_code=body.text,
                            definition=res["definition"], validation_status="VALID", execution_mode="ANALYSIS_ONLY",
                            compiler_version=nl.NL_BUILDER_VERSION, source_sha256=nl.text_sha256(body.text),
                            origin={"ai_provider": comp.provider, "ai_model": comp.model, "removed_fields": res["removed_fields"],
                                    "review_required": True})
        db.add(v)
        db.add(AuditLog(user_id=owner.id, category="CONFIG", action="strategy.create", entity_type="strategy",
                        entity_id=str(s.id), after={"name": s.name, "source_type": "NATURAL_LANGUAGE", "ai": comp.provider}))
        db.commit()
        res["saved"] = {"strategy_id": str(s.id), "strategy_version_id": str(v.id), "version": 1}
    return res
