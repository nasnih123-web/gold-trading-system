from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.database.session import get_session
from app.services import demo_data
from app.services.owner import get_or_create_owner
from app.services.quotes import all_quotes, set_manual_quote

router = APIRouter(prefix="/market", tags=["market"])
TF = Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"]


@router.get("/instruments")
def instruments() -> list[dict]:
    return demo_data.list_instruments()


@router.get("/quotes")
def quotes(db: Session = Depends(get_session)) -> list[dict]:
    """Owner-entered MANUAL quotes where present, otherwise synthetic DEMO quotes (data_quality says which)."""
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
