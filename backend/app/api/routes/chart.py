"""Chart drawings (persisted per user / account / symbol / timeframe) and SMC overlays for a stored dataset."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, ChartDrawing, TradingAccount
from app.modules.market_data.store import TF_MINUTES
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/chart", tags=["chart"])

Kind = Literal["horizontal_line", "trend_line", "vertical_line", "rectangle", "ray", "fib_retracement",
               "fib_extension", "text", "price_label", "sr_zone"]
# anchors required per kind and which coordinates each anchor needs ("tp" = time + price)
SHAPE: dict[str, tuple[int, str]] = {
    "horizontal_line": (1, "p"), "price_label": (1, "p"), "vertical_line": (1, "t"), "text": (1, "tp"),
    "trend_line": (2, "tp"), "ray": (2, "tp"), "rectangle": (2, "tp"), "fib_retracement": (2, "tp"),
    "sr_zone": (2, "p"), "fib_extension": (3, "tp"),
}
MAX_PER_CHART = 500
TIMEFRAMES = tuple(TF_MINUTES) + ("W1",)


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    t: datetime | None = None
    p: float | None = None

    @field_validator("p")
    @classmethod
    def _finite(cls, v: float | None) -> float | None:
        if v is not None and (not math.isfinite(v) or abs(v) > 1e12):
            raise ValueError("price must be a finite number")
        return v

    @field_validator("t")
    @classmethod
    def _aware(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("time must include a time zone (UTC)")
        return v.astimezone(UTC) if v else v


class Style(BaseModel):
    model_config = ConfigDict(extra="forbid")
    color: str = Field(default="#d4a843", pattern=r"^#[0-9a-fA-F]{6}$")
    width: Annotated[int, Field(ge=1, le=8)] = 2
    dash: Literal["solid", "dashed", "dotted"] = "solid"


def check_shape(kind: str, points: list[Point], text: str | None) -> None:
    n, need = SHAPE[kind]
    if len(points) != n:
        raise ValueError(f"{kind} needs exactly {n} point(s)")
    for i, pt in enumerate(points):
        if "t" in need and pt.t is None:
            raise ValueError(f"point {i + 1} of {kind} needs a time")
        if "p" in need and pt.p is None:
            raise ValueError(f"point {i + 1} of {kind} needs a price")
    if kind == "text" and not (text and text.strip()):
        raise ValueError("a text annotation needs text")


class DrawingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_.\-/]+$")
    timeframe: str
    kind: Kind
    points: list[Point] = Field(max_length=3)
    style: Style = Field(default_factory=Style)
    text: str | None = Field(default=None, max_length=500)
    visible: bool = True
    account_id: UUID | None = None

    @model_validator(mode="after")
    def _check(self) -> DrawingIn:
        if self.timeframe not in TIMEFRAMES:
            raise ValueError(f"unknown timeframe '{self.timeframe}'")
        check_shape(self.kind, self.points, self.text)
        return self


class DrawingPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: int  # must equal the stored revision (lost-update protection)
    points: list[Point] | None = Field(default=None, max_length=3)
    style: Style | None = None
    text: str | None = Field(default=None, max_length=500)
    visible: bool | None = None


def out(d: ChartDrawing) -> dict:
    return {"id": str(d.id), "symbol": d.symbol, "timeframe": d.timeframe, "kind": d.kind, "points": d.points,
            "style": d.style, "text": d.text, "visible": d.visible, "revision": d.revision,
            "account_id": str(d.account_id) if d.account_id else None, "created_at": d.created_at.isoformat(),
            "updated_at": d.updated_at.isoformat()}


def _points_json(points: list[Point]) -> list[dict]:
    return [{"t": p.t.isoformat() if p.t else None, "p": p.p} for p in points]


def _owned(db: Session, did: UUID) -> ChartDrawing:
    owner = get_or_create_owner(db)
    d = db.get(ChartDrawing, did)
    if d is None or d.user_id != owner.id:
        raise HTTPException(404, "drawing not found")
    return d


@router.get("/drawings")
def list_drawings(symbol: str, timeframe: str, account_id: UUID | None = None, include_hidden: bool = True,
                  db: Session = Depends(get_session)) -> list[dict]:
    owner = get_or_create_owner(db)
    q = select(ChartDrawing).where(ChartDrawing.user_id == owner.id, ChartDrawing.symbol == symbol,
                                   ChartDrawing.timeframe == timeframe)
    q = q.where(ChartDrawing.account_id == account_id) if account_id else q.where(ChartDrawing.account_id.is_(None))
    if not include_hidden:
        q = q.where(ChartDrawing.visible.is_(True))
    return [out(d) for d in db.scalars(q.order_by(ChartDrawing.created_at, ChartDrawing.id))]


@router.post("/drawings", status_code=201)
def create_drawing(body: DrawingIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    if body.account_id is not None:
        acc = db.get(TradingAccount, body.account_id)
        if acc is None or acc.user_id != owner.id:
            raise HTTPException(404, "account not found")
    count = db.scalar(select(func.count()).select_from(ChartDrawing).where(
        ChartDrawing.user_id == owner.id, ChartDrawing.symbol == body.symbol, ChartDrawing.timeframe == body.timeframe))
    if (count or 0) >= MAX_PER_CHART:
        raise HTTPException(409, f"at most {MAX_PER_CHART} drawings per symbol and timeframe")
    d = ChartDrawing(user_id=owner.id, account_id=body.account_id, symbol=body.symbol, timeframe=body.timeframe,
                     kind=body.kind, points=_points_json(body.points), style=body.style.model_dump(), text=body.text,
                     visible=body.visible, revision=1)
    db.add(d)
    db.flush()
    db.add(AuditLog(user_id=owner.id, category="CONFIG", action="chart.drawing.create", entity_type="chart_drawing",
                    entity_id=str(d.id), after={"kind": d.kind, "symbol": d.symbol, "timeframe": d.timeframe}))
    db.commit()
    return out(d)


@router.put("/drawings/{did}")
def update_drawing(did: UUID, body: DrawingPatch, db: Session = Depends(get_session)) -> dict:
    d = _owned(db, did)
    if body.revision != d.revision:
        raise HTTPException(409, f"drawing changed elsewhere (revision {d.revision}); reload it")
    pts = body.points if body.points is not None else [Point.model_validate(p) for p in d.points]
    text = body.text if body.text is not None else d.text
    try:
        check_shape(d.kind, pts, text)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if body.points is not None:
        d.points = _points_json(body.points)
    if body.style is not None:
        d.style = body.style.model_dump()
    if body.text is not None:
        d.text = body.text
    if body.visible is not None:
        d.visible = body.visible
    d.revision += 1
    d.updated_at = utcnow()
    db.commit()
    return out(d)


@router.delete("/drawings/{did}", status_code=204)
def delete_drawing(did: UUID, db: Session = Depends(get_session)) -> None:
    d = _owned(db, did)
    db.add(AuditLog(user_id=d.user_id, category="CONFIG", action="chart.drawing.delete", entity_type="chart_drawing",
                    entity_id=str(d.id), before={"kind": d.kind, "symbol": d.symbol, "timeframe": d.timeframe}))
    db.delete(d)
    db.commit()


# ------------------------------------------------------------------------------------------------ SMC overlays
@router.get("/smc")
def smc(dataset_id: UUID, detectors: str = "structure,fvg,order_blocks,equal_levels,sweeps,premium_discount,sessions",
        timeframe: str | None = None, swing_length: Annotated[int, Query(ge=1, le=20)] = 2,
        fvg_min_size: Annotated[float, Query(ge=0)] = 0.0, equal_tolerance: Annotated[float, Query(ge=0, le=0.05)] = 0.0003,
        last: Annotated[int, Query(ge=10, le=20000)] = 1500, as_of: datetime | None = None, provisional: bool = False,
        db: Session = Depends(get_session)) -> dict:
    """Heuristic SMC annotations for the last `last` bars of a stored dataset (optionally resampled to a higher
    timeframe). Closed bars only unless provisional=true. Indices in the answer refer to the returned `bars` list."""
    from app.api.routes.datasets import get_owned, load_candles
    from app.modules.smc.analyze import analyze
    from app.modules.smc.common import resample

    ds = get_owned(db, dataset_id)
    cs = load_candles(db, ds)
    tf = timeframe or ds.timeframe
    try:
        if tf != ds.timeframe:
            cs = resample(cs, ds.timeframe, tf)
        cs = cs[-last:]
        res = analyze(cs, tf, detectors=[d for d in detectors.split(",") if d], swing_length=swing_length,
                      fvg_min_size=fvg_min_size, equal_tolerance=equal_tolerance, as_of=as_of, provisional=provisional,
                      source_timezone="UTC")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    res |= {"dataset_id": str(ds.id), "symbol": ds.symbol, "data_class": ds.data_class, "verification": ds.verification,
            "source_timeframe": ds.timeframe, "first_bar": cs[0].t.isoformat() if cs else None,
            "last_bar": cs[-1].t.isoformat() if cs else None}
    return res
