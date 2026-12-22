"""Forward testing API (Increment 6). Runs, decisions, trades, performance report and backtest comparison.

Forward results live in forward_runs / forward_decisions / forward_trades and are never merged with backtest_runs; the
comparison endpoint shows both side by side. Entries are paper orders through the normal risk engine.
"""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_session
from app.models import ForwardDecision, ForwardRun
from app.services import forward as F
from app.services import trading as T
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/forward", tags=["forward"])


class RunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, max_length=120)
    mode: Literal["LIVE", "REPLAY"]
    strategy_version_id: UUID
    symbol: str = Field(min_length=1, max_length=40)
    timeframe: Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"]
    volume: str = Field(pattern=r"^\d+(\.\d+)?$", max_length=20)
    # LIVE
    provider_id: str | None = Field(default=None, max_length=40)
    account_id: UUID | None = None
    max_decision_delay_bars: int | None = Field(default=None, ge=1, le=10)
    # REPLAY
    dataset_id: UUID | None = None
    spread: str | None = Field(default=None, pattern=r"^\d+(\.\d+)?$", max_length=20)
    slippage: str | None = Field(default=None, pattern=r"^\d+(\.\d+)?$", max_length=20)
    initial_balance: str | None = Field(default=None, pattern=r"^\d+(\.\d+)?$", max_length=20)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")


def _err(e: Exception) -> HTTPException:
    if isinstance(e, F.ForwardError):
        return HTTPException(e.http, {"code": e.code, "message": e.message})
    if isinstance(e, T.TradingError):
        return HTTPException(e.http, {"code": e.code, "message": e.message})
    raise e


@router.post("/runs", status_code=201)
def create(body: RunIn, db: Session = Depends(get_session)) -> dict[str, Any]:
    user = get_or_create_owner(db)
    try:
        run = F.create_run(db, user, body.model_dump(exclude_none=True))
    except (F.ForwardError, T.TradingError) as e:
        db.rollback()
        raise _err(e) from e
    return F.run_out(run)


@router.get("/runs")
def list_runs(db: Session = Depends(get_session)) -> list[dict[str, Any]]:
    user = get_or_create_owner(db)
    rows = db.scalars(select(ForwardRun).where(ForwardRun.user_id == user.id).order_by(ForwardRun.created_at.desc()))
    return [F.run_out(r) for r in rows]


def _run(db: Session, run_id: UUID) -> tuple[Any, ForwardRun]:
    user = get_or_create_owner(db)
    try:
        return user, F.get_run(db, user, run_id)
    except F.ForwardError as e:
        raise _err(e) from e


@router.get("/runs/{run_id}")
def get(run_id: UUID, db: Session = Depends(get_session)) -> dict[str, Any]:
    _, run = _run(db, run_id)
    return F.report(db, run)


@router.post("/runs/{run_id}/{action}")
def act(run_id: UUID, action: Literal["start", "stop", "step"], max_bars: int = Query(500, ge=1, le=100_000),
        db: Session = Depends(get_session)) -> dict[str, Any]:
    user, run = _run(db, run_id)
    try:
        if action == "step":
            res = F.step(db, user, run, max_bars)
            return {"step": res, "run": F.run_out(run)}
        return {"run": F.run_out(F.set_status(db, user, run, action))}
    except (F.ForwardError, T.TradingError) as e:
        db.rollback()
        raise _err(e) from e


@router.get("/runs/{run_id}/decisions")
def decisions(run_id: UUID, after_seq: int = Query(0, ge=0), limit: int = Query(200, ge=1, le=2000),
              db: Session = Depends(get_session)) -> dict[str, Any]:
    _, run = _run(db, run_id)
    rows = db.scalars(select(ForwardDecision).where(ForwardDecision.run_id == run.id, ForwardDecision.seq > after_seq)
                      .order_by(ForwardDecision.seq).limit(limit))
    return {"run_id": str(run.id), "decisions": [F.decision_out(r) for r in rows]}


@router.get("/runs/{run_id}/compare")
def compare(run_id: UUID, backtest_id: UUID, db: Session = Depends(get_session)) -> dict[str, Any]:
    user, run = _run(db, run_id)
    try:
        return F.compare(db, user, run, backtest_id)
    except F.ForwardError as e:
        raise _err(e) from e


@router.get("/runs/{run_id}/verify")
def verify(run_id: UUID, db: Session = Depends(get_session)) -> dict[str, Any]:
    _, run = _run(db, run_id)
    return F.verify_chain(db, run)
