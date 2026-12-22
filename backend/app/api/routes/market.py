from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import require_admin
from app.database.session import get_session
from app.models import AuditLog, ProviderTick
from app.modules.market_data import iran as iran_units
from app.modules.market_data.adapters import ADAPTERS
from app.modules.market_data.timeseries import aggregate, gaps
from app.services import demo_data, market_feed
from app.services.owner import get_or_create_owner
from app.services.quotes import all_quotes, set_manual_quote

router = APIRouter(prefix="/market", tags=["market"])
TF = Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"]


@router.get("/instruments")
def instruments() -> list[dict]:
    return demo_data.list_instruments()


@router.get("/quotes")
def quotes(db: Session = Depends(get_session)) -> list[dict]:
    """Fresh provider quote, else MANUAL, else stale provider quote, else DEMO - each with provenance, staleness and
    a quality score (services/quotes.py)."""
    return all_quotes(db, get_or_create_owner(db))


class ManualQuoteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bid: Annotated[Decimal, Field(gt=0)]
    ask: Annotated[Decimal, Field(gt=0)]
    source: str = Field(min_length=2, max_length=200)


@router.put("/quotes/{symbol}")
def put_manual(symbol: str, body: ManualQuoteIn, db: Session = Depends(get_session)) -> dict:
    if symbol not in {i[0] for i in demo_data.INSTRUMENTS}:
        raise HTTPException(404, "Unknown symbol")
    if body.ask < body.bid:
        raise HTTPException(422, "ask must be >= bid")
    q = set_manual_quote(db, get_or_create_owner(db), symbol, body.bid, body.ask, body.source)
    db.commit()
    return {"symbol": symbol, **q, "data_quality": "MANUAL"}


@router.get("/candles/{symbol}")
def candles(symbol: str, timeframe: TF = "H1", count: int = 300) -> dict:
    if symbol not in {i[0] for i in demo_data.INSTRUMENTS}:
        raise HTTPException(404, "Unknown symbol")
    count = max(10, min(count, 2000))
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "data_quality": "DEMO",
        "is_demo": True,
        "candles": demo_data.candles(symbol, timeframe, count),
    }


# ------------------------------------------------------------------------------------------- providers (Increment 2)
@router.get("/providers")
def providers(db: Session = Depends(get_session)) -> dict:
    """Every adapter with its configuration gaps, health, last update and the symbols it can serve."""
    user = get_or_create_owner(db)
    return {"providers": market_feed.provider_status(db, user), "max_age_seconds": market_feed.max_age(db, user),
            "note": "No provider is chosen by default. An adapter is called only after its key is saved (Settings)."}


class ProviderCfgIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = True
    account_id: str | None = Field(default=None, max_length=60)
    environment: Literal["practice", "live"] | None = None
    price_unit: Literal["TOMAN", "RIAL"] | None = None
    base_url: str | None = Field(default=None, max_length=200, pattern=r"^https?://[A-Za-z0-9.-]+(:\d+)?/?$")
    symbol_map: dict[str, str] | None = None


class MarketCfgIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    providers: dict[str, ProviderCfgIn] = Field(default_factory=dict)
    priority: dict[str, list[str]] | None = None
    max_age_seconds: Annotated[int, Field(ge=5, le=86_400)] | None = None


@router.put("/providers/config", dependencies=[Depends(require_admin)])
def put_provider_config(body: MarketCfgIn, db: Session = Depends(get_session)) -> dict:
    user = get_or_create_owner(db)
    syms = {i[0] for i in demo_data.INSTRUMENTS}
    cfg = market_feed.config(db, user)
    before = dict(cfg)
    for pid, pc in body.providers.items():
        if pid not in ADAPTERS:
            raise HTTPException(404, f"unknown provider {pid}")
        if pc.symbol_map and not set(pc.symbol_map) <= syms:
            raise HTTPException(422, "symbol_map keys must be GTS symbols")
        cfg[pid] = {k: v for k, v in pc.model_dump().items() if v is not None}
    if body.priority is not None:
        for sym, ids in body.priority.items():
            if sym not in syms or not set(ids) <= set(ADAPTERS):
                raise HTTPException(422, "priority must map GTS symbols to known provider ids")
        cfg["priority"] = body.priority
    if body.max_age_seconds is not None:
        cfg["max_age_seconds"] = body.max_age_seconds
    market_feed.save_config(db, user, cfg)
    db.add(AuditLog(user_id=user.id, category="CONFIG", action="market.providers.config", entity_type="setting",
                    entity_id="market_providers", before=before, after=cfg))
    db.commit()
    return {"providers": market_feed.provider_status(db, user)}


@router.post("/providers/refresh")
def refresh(db: Session = Depends(get_session)) -> dict:
    """Poll configured providers now. NOT_CONFIGURED adapters are skipped without a network call."""
    return market_feed.poll(db, get_or_create_owner(db))


@router.get("/ticks/{symbol}")
def ticks(symbol: str, limit: int = 200, db: Session = Depends(get_session)) -> dict:
    if symbol not in {i[0] for i in demo_data.INSTRUMENTS}:
        raise HTTPException(404, "Unknown symbol")
    user = get_or_create_owner(db)
    rows = db.scalars(select(ProviderTick).where(ProviderTick.user_id == user.id, ProviderTick.symbol == symbol)
                      .order_by(ProviderTick.received_timestamp.desc()).limit(max(1, min(limit, 5000)))).all()
    return {"symbol": symbol, "ticks": [{
        "provider_id": t.provider_id, "bid": str(t.bid) if t.bid is not None else None,
        "ask": str(t.ask) if t.ask is not None else None, "last": str(t.last) if t.last is not None else None,
        "source_timestamp": t.source_timestamp.isoformat() if t.source_timestamp else None,
        "received_timestamp": t.received_timestamp.isoformat(), "provenance": t.provenance, "quality": t.quality,
        "delivery": t.delivery} for t in rows]}


@router.get("/series/{symbol}")
def series(symbol: str, timeframe: TF = "M1", hours: int = 24, db: Session = Depends(get_session)) -> dict:
    """OHLC bars built from stored provider ticks (by source time; receive time when the source gives none).
    The last bar is marked complete=false while it is still open."""
    if symbol not in {i[0] for i in demo_data.INSTRUMENTS}:
        raise HTTPException(404, "Unknown symbol")
    user = get_or_create_owner(db)
    now = market_feed.clock()
    since = now - timedelta(hours=max(1, min(hours, 24 * 90)))
    rows = db.scalars(select(ProviderTick).where(ProviderTick.user_id == user.id, ProviderTick.symbol == symbol,
                                                 ProviderTick.received_timestamp >= since)).all()
    pts: list[tuple[Any, Any]] = []
    provs = set()
    for t in rows:
        px = t.last if t.last is not None else (t.bid + t.ask) / 2 if t.bid is not None and t.ask is not None else None
        if px is not None:
            pts.append((t.source_timestamp or t.received_timestamp, px))
            provs.add(t.provenance)
    bars = aggregate(pts, timeframe, now)
    return {"symbol": symbol, "timeframe": timeframe, "provenance": sorted(provs) or None, "bars": [b.as_json() for b in bars],
            "gaps": gaps(bars, timeframe), "source": "provider_ticks", "tick_count": len(pts)}


# ------------------------------------------------------------------------------------------- Iranian units
@router.get("/iran/units")
def iran_units_table() -> dict:
    return {"units": iran_units.table(), "instrument_unit": iran_units.INSTRUMENT_UNIT,
            "note": "Physical gold units. They are not broker LOTs; a broker contract is sized by its own contract spec."}


class ConvertIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    price: Annotated[Decimal, Field(gt=0)]
    from_unit: str
    to_unit: str
    mesghal_grams: Annotated[Decimal, Field(gt=0)] | None = None
    xau_usd: Annotated[Decimal, Field(gt=0)] | None = None
    usd_irr: Annotated[Decimal, Field(gt=0)] | None = None


@router.post("/iran/convert")
def iran_convert(body: ConvertIn) -> dict:
    try:
        out: dict[str, Any] = {"price": str(iran_units.convert_price(body.price, body.from_unit, body.to_unit,
                                                                     mesghal_grams=body.mesghal_grams)),
                               "from_unit": body.from_unit, "to_unit": body.to_unit,
                               "basis": "same price per gram of pure gold"}
        if body.xau_usd and body.usd_irr:
            out["bubble_of_input"] = iran_units.bubble(body.price, body.from_unit, body.xau_usd, body.usd_irr)
    except iran_units.IranUnitError as exc:
        raise HTTPException(422, str(exc)) from exc
    return out
