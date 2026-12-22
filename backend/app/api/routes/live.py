"""Live Safety Gate and owner approval workflow (Increment 8). Nothing here sends an order: this build has no live
adapter, so GET /live/gate always reports status LIVE_ADAPTER_NOT_INCLUDED and allowed=false."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import current_role, require_admin
from app.database.session import get_session
from app.models import BrokerOrder
from app.services import live_gate as G
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/live", tags=["live-gate"])
Sym = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._\-]+$")]


def _err(e: G.ApprovalError) -> HTTPException:
    return HTTPException(e.http, {"code": e.code, "message": e.message})


@router.get("/gate")
def gate(db: Session = Depends(get_session)) -> dict:
    return G.evaluate(db, get_or_create_owner(db))


@router.get("/approvals")
def approvals(db: Session = Depends(get_session)) -> list[dict]:
    return [G.approval_out(a) for a in G.list_approvals(db, get_or_create_owner(db))]


class ApprovalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    broker: str = Field(min_length=1, max_length=80)
    account_ref: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._\-]+$")
    symbols: list[Sym] = Field(min_length=1, max_length=20)
    note: str | None = Field(default=None, max_length=500)


@router.post("/approvals", status_code=201, dependencies=[Depends(require_admin)])
def request_approval(body: ApprovalIn, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    return G.approval_out(G.request_approval(db, user, user.id, body.broker, body.account_ref, body.symbols, body.note))


class ApproveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phrase: str = Field(max_length=200)


@router.post("/approvals/{approval_id}/approve", dependencies=[Depends(require_admin)])
def approve(approval_id: UUID, body: ApproveIn, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    try:
        return G.approval_out(G.approve(db, user, user, current_role.get(), approval_id, body.phrase))
    except G.ApprovalError as e:
        raise _err(e) from e


class RevokeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(default="revoked by owner", max_length=500)


@router.post("/approvals/{approval_id}/revoke", dependencies=[Depends(require_admin)])
def revoke(approval_id: UUID, body: RevokeIn, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    try:
        return G.approval_out(G.revoke(db, user, user, approval_id, body.reason))
    except G.ApprovalError as e:
        raise _err(e) from e


@router.get("/orders")
def broker_orders(db: Session = Depends(get_session)) -> list[dict]:
    """Orders routed through a broker adapter (none can exist in this build outside tests: simulator only)."""
    user = get_or_create_owner(db)
    rows = db.scalars(select(BrokerOrder).where(BrokerOrder.user_id == user.id).order_by(BrokerOrder.created_at.desc()).limit(200))
    return [{"client_order_id": r.client_order_id, "adapter": r.adapter, "account_ref": r.account_ref, "symbol": r.symbol,
             "side": r.side, "order_type": r.order_type, "volume": str(r.volume), "state": r.state,
             "filled_volume": str(r.filled_volume), "last_error": r.last_error, "history": r.history,
             "created_at": r.created_at.isoformat()} for r in rows]
