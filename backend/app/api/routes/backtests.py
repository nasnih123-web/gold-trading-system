from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.session import get_session
from app.models import BacktestRun, StrategyVersion
from app.modules.backtesting.csv_import import CsvError, parse_csv
from app.modules.backtesting.engine import BacktestConfig, Candle, run_backtest, summarize
from app.modules.strategies.rules import StrategyDefinition
from app.services import demo_data
from app.services.owner import get_or_create_owner

router = APIRouter(prefix="/backtests", tags=["backtests"])
Pos = Annotated[Decimal, Field(ge=0)]


class BacktestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy_version_id: UUID | None = None
    definition: StrategyDefinition | None = None
    symbol: str = "XAUUSD"
    timeframe: Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"] = "H1"
    data_source: Literal["DEMO", "CSV"] = "DEMO"
    bars: Annotated[int, Field(ge=50, le=20_000)] = 2000
    csv: str | None = Field(default=None, max_length=30_000_000)
    initial_capital: Annotated[Decimal, Field(gt=0)] = Decimal("100")
    volume_lots: Annotated[Decimal, Field(gt=0)] = Decimal("0.01")
    contract_size: Annotated[Decimal, Field(gt=0)]
    spread: Pos = Decimal("0")
    slippage: Pos = Decimal("0")
    commission_per_lot: Pos = Decimal("0")
    oos_fraction: Annotated[float, Field(ge=0, lt=0.9)] = 0.3
    monte_carlo_runs: Annotated[int, Field(ge=0, le=5000)] = 1000
    save: bool = True

    @model_validator(mode="after")
    def _check(self) -> BacktestIn:
        if (self.strategy_version_id is None) == (self.definition is None):
            raise ValueError("give exactly one of strategy_version_id or definition")
        if self.data_source == "CSV" and not self.csv:
            raise ValueError("data_source CSV requires csv")
        return self


def _demo_candles(symbol: str, tf: str, bars: int) -> list[Candle]:
    from datetime import datetime

    return [Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"]) for k in demo_data.candles(symbol, tf, bars)]


@router.post("")
def run(body: BacktestIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    if body.strategy_version_id:
        v = db.get(StrategyVersion, body.strategy_version_id)
        if v is None:
            raise HTTPException(404, "strategy version not found")
        defn = StrategyDefinition.model_validate(v.definition)
    else:
        assert body.definition is not None
        defn = body.definition
    if body.data_source == "CSV":
        try:
            candles = parse_csv(body.csv or "")
        except CsvError as exc:
            raise HTTPException(422, f"CSV: {exc}") from exc
        if len(candles) < 50:
            raise HTTPException(422, "CSV: at least 50 bars required")
    else:
        if body.symbol not in {i[0] for i in demo_data.INSTRUMENTS}:
            raise HTTPException(404, "unknown symbol")
        candles = _demo_candles(body.symbol, body.timeframe, body.bars)
    cfg = BacktestConfig(
        body.initial_capital,
        body.volume_lots,
        body.contract_size,
        body.spread,
        body.slippage,
        body.commission_per_lot,
        body.oos_fraction,
        body.monte_carlo_runs,
    )
    summary = summarize(run_backtest(defn, candles, cfg), cfg, body.timeframe)
    meta = {
        "data_source": body.data_source,
        "is_demo": body.data_source == "DEMO",
        "bar_count": len(candles),
        "first_bar": candles[0].t.isoformat(),
        "last_bar": candles[-1].t.isoformat(),
        "execution_model": "next_bar_open; stop-before-target when both touched in one bar",
    }
    if body.data_source == "DEMO":
        summary["warnings"].insert(0, "Ran on synthetic DEMO candles - results say nothing about real market performance.")
    run_id = None
    if body.save:
        cfg_json = body.model_dump(mode="json", exclude={"csv", "definition"}) | {"definition": defn.model_dump(mode="json")}
        r = BacktestRun(
            user_id=owner.id,
            strategy_version_id=body.strategy_version_id,
            symbol=body.symbol,
            timeframe=body.timeframe,
            data_source=body.data_source,
            bar_count=len(candles),
            config=cfg_json,
            summary={k: summary[k] for k in ("metrics", "in_sample", "out_of_sample", "monte_carlo", "warnings")} | meta,
        )
        db.add(r)
        db.commit()
        run_id = str(r.id)
    return {"id": run_id, **meta, **summary}


@router.get("")
def history(db: Session = Depends(get_session), limit: int = 20) -> list[dict]:
    owner = get_or_create_owner(db)
    rows = db.scalars(
        select(BacktestRun).where(BacktestRun.user_id == owner.id).order_by(BacktestRun.created_at.desc()).limit(min(limit, 100))
    )
    return [
        {
            "id": str(r.id),
            "created_at": r.created_at.isoformat(),
            "symbol": r.symbol,
            "timeframe": r.timeframe,
            "data_source": r.data_source,
            "bar_count": r.bar_count,
            "strategy_version_id": str(r.strategy_version_id) if r.strategy_version_id else None,
            "metrics": r.summary.get("metrics"),
        }
        for r in rows
    ]
