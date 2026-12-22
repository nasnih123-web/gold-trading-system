"""Historical data store. Datasets are immutable; each is classified DEMO, FIXTURE or REAL (owner-declared)."""

from __future__ import annotations

import hashlib
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.database.session import get_session
from app.models import AuditLog, BacktestRun, MarketCandle, MarketDataset
from app.modules.backtesting.csv_import import CsvError, parse_csv
from app.modules.backtesting.engine import Candle
from app.modules.instruments.contract import dec_str
from app.modules.market_data.store import candles_sha256, validate
from app.services import demo_data
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/datasets", tags=["datasets"])
TF = Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"]
SYMBOLS = {i[0] for i in demo_data.INSTRUMENTS}
DEMO_GENERATOR = "synthetic generator demo_data.candles v1 (seed = symbol:timeframe)"


class ImportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str
    timeframe: TF
    data_class: Literal["FIXTURE", "REAL"]  # no default: the owner must say what the file is
    source_label: str = Field(min_length=3, max_length=500)
    filename: str | None = Field(default=None, max_length=255)
    csv: str = Field(min_length=1, max_length=30_000_000)
    source_timezone: str = Field(default="UTC", max_length=40)  # IANA zone of naive timestamps (broker server time)


class DemoIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str
    timeframe: TF = "H1"
    bars: Annotated[int, Field(ge=50, le=20_000)] = 2000


def out(d: MarketDataset) -> dict:
    return {
        "id": str(d.id),
        "symbol": d.symbol,
        "timeframe": d.timeframe,
        "data_class": d.data_class,
        "source_label": d.source_label,
        "original_filename": d.original_filename,
        "file_sha256": d.file_sha256,
        "data_sha256": d.data_sha256,
        "bar_count": d.bar_count,
        "first_bar": d.first_bar.isoformat(),
        "last_bar": d.last_bar.isoformat(),
        "timezone": d.timezone,
        "source_timezone": d.timezone,
        "verification": d.verification,
        "validation": d.validation,
        "created_at": d.created_at.isoformat(),
    }


def _store(
    db: Session,
    owner_id: UUID,
    symbol: str,
    tf: str,
    data_class: str,
    label: str,
    candles: list[Candle],
    filename: str | None,
    file_sha: str | None,
    source_tz: str = "UTC",
) -> tuple[MarketDataset, bool]:
    if symbol not in SYMBOLS:
        raise HTTPException(404, "unknown symbol")
    if len(candles) < 50:
        raise HTTPException(422, "at least 50 bars required")
    sha = candles_sha256(candles)
    existing = db.scalar(
        select(MarketDataset).where(
            MarketDataset.user_id == owner_id,
            MarketDataset.symbol == symbol,
            MarketDataset.timeframe == tf,
            MarketDataset.data_sha256 == sha,
        )
    )
    if existing:
        if existing.data_class != data_class:
            raise HTTPException(409, f"identical candles already stored as {existing.data_class}; a dataset has one class")
        return existing, True
    ds = MarketDataset(
        user_id=owner_id,
        symbol=symbol,
        timeframe=tf,
        data_class=data_class,
        source_label=label,
        original_filename=filename,
        file_sha256=file_sha,
        data_sha256=sha,
        bar_count=len(candles),
        first_bar=candles[0].t,
        last_bar=candles[-1].t,
        timezone=source_tz,
        validation=validate(candles, tf),
        verification="USER_DECLARED" if data_class == "REAL" else "NOT_APPLICABLE",
    )
    db.add(ds)
    db.flush()
    db.execute(
        insert(MarketCandle),
        [
            {
                "dataset_id": ds.id,
                "t": k.t,
                "o": Decimal(repr(k.o)),
                "h": Decimal(repr(k.h)),
                "l": Decimal(repr(k.l)),
                "c": Decimal(repr(k.c)),
            }
            for k in candles
        ],
    )
    db.add(
        AuditLog(
            user_id=owner_id,
            category="CONFIG",
            action="dataset.create",
            entity_type="market_dataset",
            entity_id=str(ds.id),
            after={"symbol": symbol, "timeframe": tf, "data_class": data_class, "data_sha256": sha},
        )
    )
    db.commit()
    return ds, False


@router.post("", status_code=201)
def import_csv(body: ImportIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    try:
        candles = parse_csv(body.csv, source_tz=body.source_timezone)
    except CsvError as exc:
        raise HTTPException(422, f"CSV: {exc}") from exc
    ds, dup = _store(
        db,
        owner.id,
        body.symbol,
        body.timeframe,
        body.data_class,
        body.source_label.strip(),
        candles,
        body.filename,
        hashlib.sha256(body.csv.encode()).hexdigest(),
        body.source_timezone,
    )
    return {**out(ds), "duplicate": dup}


@router.post("/demo", status_code=201)
def store_demo(body: DemoIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    candles = [
        Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"])
        for k in demo_data.candles(body.symbol, body.timeframe, body.bars)
    ]
    ds, dup = _store(db, owner.id, body.symbol, body.timeframe, "DEMO", DEMO_GENERATOR, candles, None, None)
    return {**out(ds), "duplicate": dup}


@router.get("")
def list_datasets(db: Session = Depends(get_session)) -> list[dict]:
    owner = get_or_create_owner(db)
    return [
        out(d)
        for d in db.scalars(
            select(MarketDataset).where(MarketDataset.user_id == owner.id).order_by(MarketDataset.created_at.desc())
        )
    ]


def get_owned(db: Session, dataset_id: UUID) -> MarketDataset:
    owner = get_or_create_owner(db)
    ds = db.get(MarketDataset, dataset_id)
    if ds is None or ds.user_id != owner.id:
        raise HTTPException(404, "dataset not found")
    return ds


def load_candles(db: Session, ds: MarketDataset) -> list[Candle]:
    rows = db.execute(
        select(MarketCandle.t, MarketCandle.o, MarketCandle.h, MarketCandle.l, MarketCandle.c)
        .where(MarketCandle.dataset_id == ds.id)
        .order_by(MarketCandle.t)
    )
    from datetime import UTC

    return [Candle(t if t.tzinfo else t.replace(tzinfo=UTC), float(o), float(h), float(lo), float(c)) for t, o, h, lo, c in rows]


@router.get("/{dataset_id}")
def get_dataset(dataset_id: UUID, db: Session = Depends(get_session)) -> dict:
    return out(get_owned(db, dataset_id))


@router.get("/{dataset_id}/candles")
def get_candles(dataset_id: UUID, offset: int = 0, limit: int = 500, db: Session = Depends(get_session)) -> dict:
    ds = get_owned(db, dataset_id)
    limit = max(1, min(limit, 5000))
    rows = db.execute(
        select(MarketCandle).where(MarketCandle.dataset_id == ds.id).order_by(MarketCandle.t).offset(max(0, offset)).limit(limit)
    ).scalars()
    return {
        "dataset_id": str(ds.id),
        "data_class": ds.data_class,
        "offset": offset,
        "candles": [
            {"t": r.t.isoformat(), "o": dec_str(r.o), "h": dec_str(r.h), "l": dec_str(r.l), "c": dec_str(r.c)} for r in rows
        ],
    }


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(dataset_id: UUID, db: Session = Depends(get_session)) -> None:
    ds = get_owned(db, dataset_id)
    used = db.scalar(select(func.count()).select_from(BacktestRun).where(BacktestRun.dataset_id == ds.id))
    if used:
        raise HTTPException(409, f"{used} stored backtest(s) use this dataset; it is kept so they stay reproducible")
    db.execute(delete(MarketCandle).where(MarketCandle.dataset_id == ds.id))
    db.add(
        AuditLog(
            user_id=ds.user_id,
            category="CONFIG",
            action="dataset.delete",
            entity_type="market_dataset",
            entity_id=str(ds.id),
            before={"data_sha256": ds.data_sha256},
        )
    )
    db.delete(ds)
    db.commit()
