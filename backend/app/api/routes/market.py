from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException

from app.services import demo_data

router = APIRouter(prefix="/market", tags=["market (DEMO)"])
TF = Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"]


@router.get("/instruments")
def instruments() -> list[dict]:
    return demo_data.list_instruments()


@router.get("/quotes")
def quotes() -> list[dict]:
    return demo_data.quotes()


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
