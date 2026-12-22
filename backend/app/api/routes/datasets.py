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

from app.database.base import utcnow
from app.database.session import get_session
from app.models import AuditLog, BacktestRun, DatasetUpload, DatasetUploadChunk, MarketCandle, MarketDataset
from app.modules.backtesting.csv_import import CsvError, parse_csv, zone
from app.modules.backtesting.engine import Candle
from app.modules.instruments.contract import dec_str
from app.modules.market_data.store import candles_sha256, validate
from app.modules.market_data.timeseries import IncrementalValidator, StreamingCsv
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


# --------------------------------------------------------------------------------- chunked / streaming import (#29)
MAX_CHUNK_CHARS = 8_000_000
MAX_UPLOAD_BYTES = 512 * 1024 * 1024
MAX_STREAM_ROWS = 2_000_000
INSERT_BATCH = 5_000


class UploadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str
    timeframe: TF
    data_class: Literal["FIXTURE", "REAL"]
    source_label: str = Field(min_length=3, max_length=500)
    filename: str | None = Field(default=None, max_length=255)
    source_timezone: str = Field(default="UTC", max_length=40)


class ChunkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    data: str = Field(min_length=1, max_length=MAX_CHUNK_CHARS)
    sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


def _upload(db: Session, upload_id: UUID) -> DatasetUpload:
    u = db.get(DatasetUpload, upload_id)
    if u is None or u.user_id != get_or_create_owner(db).id:
        raise HTTPException(404, "upload not found")
    return u


def _upload_out(u: DatasetUpload) -> dict:
    return {"id": str(u.id), "symbol": u.symbol, "timeframe": u.timeframe, "data_class": u.data_class, "status": u.status,
            "chunks": u.chunks, "bytes": u.bytes, "error": u.error, "dataset_id": str(u.dataset_id) if u.dataset_id else None}


@router.post("/uploads", status_code=201)
def start_upload(body: UploadIn, db: Session = Depends(get_session)) -> dict:
    """Start a chunked import: PUT each chunk in order (any split, even mid-line), then POST .../complete."""
    if body.symbol not in SYMBOLS:
        raise HTTPException(404, "unknown symbol")
    try:
        zone(body.source_timezone)
    except CsvError as exc:
        raise HTTPException(422, str(exc)) from exc
    owner = get_or_create_owner(db)
    u = DatasetUpload(user_id=owner.id, symbol=body.symbol, timeframe=body.timeframe, data_class=body.data_class,
                      source_label=body.source_label.strip(), original_filename=body.filename,
                      source_timezone=body.source_timezone)
    db.add(u)
    db.commit()
    return _upload_out(u)


@router.put("/uploads/{upload_id}/chunks/{seq}")
def put_chunk(upload_id: UUID, seq: int, body: ChunkIn, db: Session = Depends(get_session)) -> dict:
    u = _upload(db, upload_id)
    if u.status != "OPEN":
        raise HTTPException(409, f"upload is {u.status}")
    if seq != u.chunks:
        raise HTTPException(409, f"expected chunk {u.chunks}, got {seq} (chunks must arrive in order)")
    digest = hashlib.sha256(body.data.encode()).hexdigest()
    if body.sha256 and body.sha256 != digest:
        raise HTTPException(422, "chunk sha256 mismatch (corrupted in transit)")
    size = len(body.data.encode())
    if u.bytes + size > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"upload larger than {MAX_UPLOAD_BYTES} bytes")
    db.add(DatasetUploadChunk(upload_id=u.id, seq=seq, data=body.data, sha256=digest))
    u.chunks += 1
    u.bytes += size
    db.commit()
    return _upload_out(u)


@router.get("/uploads/{upload_id}")
def get_upload(upload_id: UUID, db: Session = Depends(get_session)) -> dict:
    return _upload_out(_upload(db, upload_id))


@router.post("/uploads/{upload_id}/complete", status_code=201)
def complete_upload(upload_id: UUID, db: Session = Depends(get_session)) -> dict:
    """Stream the chunks through the parser, insert candles in batches, hash and validate incrementally.
    Identical content already stored -> the new rows are rolled back and the existing dataset is returned."""
    u = _upload(db, upload_id)
    if u.status == "COMPLETE" and u.dataset_id:
        return {**out(db.get(MarketDataset, u.dataset_id)), "duplicate": True, "upload": _upload_out(u)}  # type: ignore[arg-type]
    if u.status != "OPEN" or u.chunks == 0:
        raise HTTPException(409, "upload has no chunks or is not open")
    parser = StreamingCsv(u.source_timezone, MAX_STREAM_ROWS)
    val = IncrementalValidator(u.timeframe)
    file_sha = hashlib.sha256()
    ds = MarketDataset(user_id=u.user_id, symbol=u.symbol, timeframe=u.timeframe, data_class=u.data_class,
                       source_label=u.source_label, original_filename=u.original_filename, data_sha256="pending",
                       bar_count=0, first_bar=utcnow(), last_bar=utcnow(), timezone=u.source_timezone, validation={},
                       verification="USER_DECLARED" if u.data_class == "REAL" else "NOT_APPLICABLE")
    sp = db.begin_nested()
    batch: list[dict] = []
    first = last = None

    def flush() -> None:
        if batch:
            db.execute(insert(MarketCandle), batch)
            batch.clear()

    try:
        db.add(ds)
        db.flush()
        seqs = db.scalars(select(DatasetUploadChunk.seq).where(DatasetUploadChunk.upload_id == u.id)
                          .order_by(DatasetUploadChunk.seq)).all()
        for i, seq in enumerate(seqs):
            data = db.scalar(select(DatasetUploadChunk.data).where(DatasetUploadChunk.upload_id == u.id,
                                                                   DatasetUploadChunk.seq == seq)) or ""
            file_sha.update(data.encode())
            for k in parser.feed(data, final=False):
                val.add(k)
                first = first or k.t
                last = k.t
                batch.append({"dataset_id": ds.id, "t": k.t, "o": Decimal(repr(k.o)), "h": Decimal(repr(k.h)),
                              "l": Decimal(repr(k.l)), "c": Decimal(repr(k.c))})
                if len(batch) >= INSERT_BATCH:
                    flush()
            if i == len(seqs) - 1:
                for k in parser.close():
                    val.add(k)
                    first = first or k.t
                    last = k.t
                    batch.append({"dataset_id": ds.id, "t": k.t, "o": Decimal(repr(k.o)), "h": Decimal(repr(k.h)),
                                  "l": Decimal(repr(k.l)), "c": Decimal(repr(k.c))})
        flush()
        if val.n < 50:
            raise CsvError("at least 50 bars required")
    except CsvError as exc:
        sp.rollback()
        u.status, u.error = "FAILED", str(exc)[:500]
        db.commit()
        raise HTTPException(422, f"CSV: {exc}") from exc
    sha = val.data_sha256
    existing = db.scalar(select(MarketDataset).where(MarketDataset.user_id == u.user_id, MarketDataset.symbol == u.symbol,
                                                     MarketDataset.timeframe == u.timeframe, MarketDataset.data_sha256 == sha))
    if existing is not None:
        sp.rollback()
        if existing.data_class != u.data_class:
            u.status, u.error = "FAILED", f"identical candles already stored as {existing.data_class}"
            db.commit()
            raise HTTPException(409, f"identical candles already stored as {existing.data_class}; a dataset has one class")
        u.status, u.dataset_id, u.completed_at = "COMPLETE", existing.id, utcnow()
        db.execute(delete(DatasetUploadChunk).where(DatasetUploadChunk.upload_id == u.id))
        db.commit()
        return {**out(existing), "duplicate": True, "upload": _upload_out(u)}
    ds.data_sha256, ds.file_sha256, ds.bar_count = sha, file_sha.hexdigest(), val.n
    ds.first_bar, ds.last_bar, ds.validation = first, last, val.report()  # type: ignore[assignment]
    sp.commit()
    db.add(AuditLog(user_id=u.user_id, category="CONFIG", action="dataset.create", entity_type="market_dataset",
                    entity_id=str(ds.id), after={"symbol": u.symbol, "timeframe": u.timeframe, "data_class": u.data_class,
                                                 "data_sha256": sha, "chunked": True, "chunks": u.chunks}))
    u.status, u.dataset_id, u.completed_at = "COMPLETE", ds.id, utcnow()
    db.execute(delete(DatasetUploadChunk).where(DatasetUploadChunk.upload_id == u.id))
    db.commit()
    return {**out(ds), "duplicate": False, "upload": _upload_out(u)}
