from __future__ import annotations

from dataclasses import asdict, fields
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.datasets import get_owned, load_candles
from app.api.routes.instruments import to_spec
from app.database.session import get_session
from app.models import AuditLog, BacktestRun, ContractSpec, WalkForwardRun
from app.modules.backtesting.csv_import import CsvError, parse_csv
from app.modules.backtesting.engine import ENGINE_VERSION, BacktestConfig, Candle, run_backtest, summarize
from app.modules.instruments.contract import REQUIRED_FOR_SIZING
from app.modules.market_data.store import candles_sha256, canonical_sha256
from app.modules.optimization.walkforward import OptimizationError, walk_forward
from app.modules.strategies.rules import StrategyDefinition
from app.services import demo_data
from app.services.owner import get_or_create_owner
from app.services.ownership import NotOwned, owned_version

router = APIRouter(prefix="/backtests", tags=["backtests"])
Pos = Annotated[Decimal, Field(ge=0)]


class BacktestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    strategy_version_id: UUID | None = None
    definition: StrategyDefinition | None = None
    symbol: str = "XAUUSD"
    timeframe: Literal["M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1"] = "H1"
    data_source: Literal["DEMO", "CSV", "DATASET"] = "DEMO"
    dataset_id: UUID | None = None
    bars: Annotated[int, Field(ge=50, le=20_000)] = 2000
    csv: str | None = Field(default=None, max_length=30_000_000)
    initial_capital: Annotated[Decimal, Field(gt=0)] = Decimal("100")
    volume_lots: Annotated[Decimal, Field(gt=0)] = Decimal("0.01")
    contract_size: Annotated[Decimal | None, Field(default=None, gt=0)] = None
    tick_size: Annotated[Decimal | None, Field(default=None, gt=0)] = None
    tick_value: Annotated[Decimal | None, Field(default=None, gt=0)] = None
    leverage: Annotated[Decimal | None, Field(default=None, gt=0)] = None
    margin_rate: Annotated[Decimal | None, Field(default=None, gt=0, le=1)] = None
    use_saved_spec: bool = False  # take contract size, ticks, volumes, leverage, spread, commission from the saved spec
    spec_profile: str = Field(default="default", min_length=1, max_length=60)
    account_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3,10}$")
    tick_value_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3,10}$")
    fx_rate: Annotated[Decimal | None, Field(default=None, gt=0)] = None  # explicit; 1 tick_value_currency = fx account
    stop_out: bool = True
    negative_balance_protection: bool = False
    swap_long_per_lot_night: Decimal = Decimal("0")
    swap_short_per_lot_night: Decimal = Decimal("0")
    mc_method: Literal["shuffle", "bootstrap", "block_bootstrap"] = "shuffle"
    spread: Pos = Decimal("0")
    slippage: Pos = Decimal("0")
    commission_per_lot: Pos = Decimal("0")
    oos_fraction: Annotated[float, Field(ge=0, lt=0.9)] = 0.3
    monte_carlo_runs: Annotated[int, Field(ge=0, le=5000)] = 1000
    sizing: Literal["fixed", "risk"] = "fixed"
    risk_pct: Annotated[Decimal, Field(gt=0, le=100)] = Decimal("1")
    min_lot: Annotated[Decimal, Field(gt=0)] = Decimal("0.01")
    lot_step: Annotated[Decimal, Field(gt=0)] = Decimal("0.01")
    max_lot: Annotated[Decimal, Field(gt=0)] = Decimal("100")
    save: bool = True

    @model_validator(mode="after")
    def _check(self) -> BacktestIn:
        if (self.strategy_version_id is None) == (self.definition is None):
            raise ValueError("give exactly one of strategy_version_id or definition")
        if not self.use_saved_spec and self.contract_size is None:
            raise ValueError("contract_size is required (or use_saved_spec=true); it is never assumed")
        if (self.tick_size is None) != (self.tick_value is None):
            raise ValueError("give both tick_size and tick_value, or neither")
        if self.data_source == "CSV" and not self.csv:
            raise ValueError("data_source CSV requires csv")
        if (self.data_source == "DATASET") != (self.dataset_id is not None):
            raise ValueError("data_source DATASET requires dataset_id (and only then)")
        if (not self.use_saved_spec and self.tick_value_currency and self.account_currency
                and self.tick_value_currency != self.account_currency and self.fx_rate is None):
            raise ValueError("CURRENCY_CONVERSION_REQUIRED: tick value and account currencies differ; give fx_rate")
        return self


def _demo_candles(symbol: str, tf: str, bars: int) -> list[Candle]:
    from datetime import datetime

    return [Candle(datetime.fromisoformat(k["t"]), k["o"], k["h"], k["l"], k["c"]) for k in demo_data.candles(symbol, tf, bars)]


def _definition(body: BacktestIn, db: Session) -> StrategyDefinition:
    if body.strategy_version_id:
        try:  # owned through its strategy; another tenant's version is answered 404 (review B1)
            v = owned_version(db, get_or_create_owner(db), body.strategy_version_id)
        except NotOwned as exc:
            raise HTTPException(404, "strategy version not found") from exc
        defn = StrategyDefinition.model_validate(v.definition)
    else:
        assert body.definition is not None
        defn = body.definition
    return defn


class Data:
    """Candles plus their provenance. data_class: DEMO | FIXTURE | REAL | UNDECLARED (inline CSV, not stored)."""

    def __init__(self, candles: list[Candle], data_class: str, dataset_id: UUID | None) -> None:
        self.candles, self.data_class, self.dataset_id = candles, data_class, dataset_id
        self.sha256 = candles_sha256(candles)


def _candles(body: BacktestIn, db: Session) -> Data:
    if body.data_source == "DATASET":
        assert body.dataset_id is not None
        ds = get_owned(db, body.dataset_id)
        if ds.symbol != body.symbol or ds.timeframe != body.timeframe:
            raise HTTPException(422, f"dataset is {ds.symbol} {ds.timeframe}; request says {body.symbol} {body.timeframe}")
        return Data(load_candles(db, ds), ds.data_class, ds.id)
    if body.data_source == "CSV":
        try:
            candles = parse_csv(body.csv or "")
        except CsvError as exc:
            raise HTTPException(422, f"CSV: {exc}") from exc
        if len(candles) < 50:
            raise HTTPException(422, "CSV: at least 50 bars required")
        return Data(candles, "UNDECLARED", None)
    if body.symbol not in {i[0] for i in demo_data.INSTRUMENTS}:
        raise HTTPException(404, "unknown symbol")
    return Data(_demo_candles(body.symbol, body.timeframe, body.bars), "DEMO", None)


def cfg_to_json(cfg: BacktestConfig) -> dict:
    return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in asdict(cfg).items()}


DECIMAL_FIELDS = {f.name for f in fields(BacktestConfig) if "Decimal" in str(f.type)}


def cfg_from_json(d: dict) -> BacktestConfig:
    """Rebuild an engine config from storage. Fields added after the run was stored keep their defaults."""
    kw: dict[str, Any] = {}
    for f in fields(BacktestConfig):
        if f.name not in d:
            continue
        v = d[f.name]
        kw[f.name] = Decimal(v) if (isinstance(v, str) and f.name in DECIMAL_FIELDS) else v
    return BacktestConfig(**kw)


def result_sha256(summary: dict) -> str:
    keys = ("metrics", "in_sample", "out_of_sample", "monthly_returns", "monte_carlo", "trades")
    return canonical_sha256({k: summary[k] for k in keys})


def _config(body: BacktestIn, db: Session) -> tuple[BacktestConfig, dict[str, Any]]:
    """Inline values are always UNVERIFIED. A saved spec keeps its own verification state."""
    if body.use_saved_spec:
        owner = get_or_create_owner(db)
        row = db.scalar(select(ContractSpec).where(ContractSpec.user_id == owner.id, ContractSpec.symbol == body.symbol,
                                                   ContractSpec.profile == body.spec_profile))
        spec = to_spec(row, db)
        missing = spec.missing(("contract_size",) + REQUIRED_FOR_SIZING)
        if row is None or missing:
            raise HTTPException(
                422, f"saved contract spec for {body.symbol} ({body.spec_profile}) is missing: {', '.join(missing) or 'all fields'}"
            )
        if spec.conversion_missing():
            raise HTTPException(
                422, f"CURRENCY_CONVERSION_REQUIRED: tick value in {spec.tick_value_currency}, account in "
                f"{spec.account_currency or '?'}; save an explicit FX rate first"
            )
        assert spec.contract_size and spec.min_volume and spec.volume_step
        cfg = BacktestConfig(
            body.initial_capital,
            body.volume_lots,
            spec.contract_size,
            spec.spread or Decimal(0),
            body.slippage,
            spec.commission_per_lot_side or Decimal(0),
            body.oos_fraction,
            body.monte_carlo_runs,
            sizing=body.sizing,
            risk_pct=body.risk_pct,
            min_lot=spec.min_volume,
            lot_step=spec.volume_step,
            max_lot=spec.max_volume or Decimal("1e9"),
            tick_size=spec.tick_size,
            tick_value=spec.tick_value,
            leverage=spec.leverage,
            margin_rate=spec.margin_rate,
            spec_verified=spec.is_verified,
            account_currency=spec.account_currency,
            tick_value_currency=spec.tick_value_currency,
            fx_rate=spec.fx_rate if spec.cross_currency else None,
            **_account_model(body),
        )
        meta: dict[str, Any] = {"source": "saved", "profile": body.spec_profile, "verification": row.verification, "unit": spec.unit}
        if spec.cross_currency:
            meta["fx"] = {"from": spec.tick_value_currency, "to": spec.account_currency, "rate": str(spec.fx_rate),
                          "source": spec.fx_source}
        return cfg, meta
    assert body.contract_size is not None
    cfg = BacktestConfig(
        body.initial_capital,
        body.volume_lots,
        body.contract_size,
        body.spread,
        body.slippage,
        body.commission_per_lot,
        body.oos_fraction,
        body.monte_carlo_runs,
        sizing=body.sizing,
        risk_pct=body.risk_pct,
        min_lot=body.min_lot,
        lot_step=body.lot_step,
        max_lot=body.max_lot,
        tick_size=body.tick_size,
        tick_value=body.tick_value,
        leverage=body.leverage,
        margin_rate=body.margin_rate,
        account_currency=body.account_currency,
        tick_value_currency=body.tick_value_currency,
        fx_rate=body.fx_rate,
        **_account_model(body),
    )
    return cfg, {"source": "inline", "verification": "UNVERIFIED"}


def _account_model(body: BacktestIn) -> dict:
    return {
        "stop_out": body.stop_out,
        "negative_balance_protection": body.negative_balance_protection,
        "swap_long_per_lot_night": body.swap_long_per_lot_night,
        "swap_short_per_lot_night": body.swap_short_per_lot_night,
        "mc_method": body.mc_method,
    }


@router.post("")
def run(body: BacktestIn, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    defn = _definition(body, db)
    data = _candles(body, db)
    candles = data.candles
    cfg, spec_meta = _config(body, db)
    result = run_backtest(defn, candles, cfg)
    summary = summarize(result, cfg, body.timeframe)
    summary["skipped_signals"] = result.skipped_too_small
    meta = {
        "data_source": body.data_source,
        "data_class": data.data_class,
        "dataset_id": str(data.dataset_id) if data.dataset_id else None,
        "is_demo": data.data_class == "DEMO",
        "bar_count": len(candles),
        "first_bar": candles[0].t.isoformat(),
        "last_bar": candles[-1].t.isoformat(),
        "execution_model": "next_bar_open; stop-before-target when both touched in one bar",
        "contract_spec": spec_meta,
        "sizing": {
            "mode": body.sizing,
            "risk_pct": str(body.risk_pct) if body.sizing == "risk" else None,
            "min_lot": str(cfg.min_lot),
            "lot_step": str(cfg.lot_step),
        },
    }
    if spec_meta["verification"] == "UNVERIFIED":
        summary["warnings"].insert(0, "Contract specification UNVERIFIED: money figures depend on unconfirmed broker values.")
    elif spec_meta["verification"] == "USER_VERIFIED":
        summary["warnings"].insert(0, "Contract specification USER_VERIFIED: confirmed by the owner, not cross-checked by a provider.")
    if data.data_class == "DEMO":
        summary["warnings"].insert(0, "Ran on synthetic DEMO candles - results say nothing about real market performance.")
    elif data.data_class == "FIXTURE":
        summary["warnings"].insert(0, "Ran on a FIXTURE dataset (test data) - not a market result.")
    elif data.data_class == "UNDECLARED":
        summary["warnings"].insert(
            0, "Inline CSV is unclassified and not stored: import it as a dataset to classify it and reproduce this run."
        )
    summary["skipped_margin"] = result.skipped_margin
    summary["stop_outs"] = result.stop_outs
    engine_cfg = cfg_to_json(cfg)
    config_doc = {
        "request": body.model_dump(mode="json", exclude={"csv", "save", "definition"}),
        "engine_config": engine_cfg,
        "definition": defn.model_dump(mode="json"),
    }
    repro = {
        "engine_version": ENGINE_VERSION,
        "data_sha256": data.sha256,
        "config_sha256": canonical_sha256(config_doc),
        "result_sha256": result_sha256(summary),
        "reproducible_from_storage": data.data_class in ("DEMO", "FIXTURE", "REAL"),
    }
    run_id = None
    if body.save:
        cfg_json = config_doc
        r = BacktestRun(
            user_id=owner.id,
            strategy_version_id=body.strategy_version_id,
            symbol=body.symbol,
            timeframe=body.timeframe,
            data_source=body.data_source,
            bar_count=len(candles),
            config=cfg_json,
            dataset_id=data.dataset_id,
            data_class=data.data_class,
            engine_version=ENGINE_VERSION,
            data_sha256=repro["data_sha256"],
            config_sha256=repro["config_sha256"],
            result_sha256=repro["result_sha256"],
            summary={k: summary[k] for k in ("metrics", "in_sample", "out_of_sample", "monte_carlo", "warnings")} | meta,
        )
        db.add(r)
        db.commit()
        run_id = str(r.id)
    return {"id": run_id, **meta, **summary, "reproducibility": repro}


class WalkForwardIn(BacktestIn):
    grid: dict[str, list[float | int]] = Field(min_length=1)
    save_run: bool = True
    objective: Literal["profit_factor", "expectancy", "net_profit"] = "profit_factor"
    min_trades: Annotated[int, Field(ge=1, le=1000)] = 10
    folds: Annotated[int, Field(ge=2, le=10)] = 4
    train_ratio: Annotated[int, Field(ge=1, le=6)] = 3


@router.post("/walk-forward")
def walk_forward_run(body: WalkForwardIn, db: Session = Depends(get_session)) -> dict:
    defn = _definition(body, db)
    data = _candles(body, db)
    candles = data.candles
    try:
        out = walk_forward(
            defn.model_dump(mode="json"),
            candles,
            _config(body, db)[0],
            {k: list(v) for k, v in body.grid.items()},
            body.objective,
            body.min_trades,
            folds=body.folds,
            train_ratio=body.train_ratio,
        )
    except OptimizationError as exc:
        raise HTTPException(422, str(exc)) from exc
    warnings = []
    if data.data_class == "DEMO":
        warnings.append("Ran on synthetic DEMO candles - results say nothing about real market performance.")
    elif data.data_class != "REAL":
        warnings.append(f"Data class {data.data_class}: not a market result.")
    if out["efficiency"] is not None and out["efficiency"] < 0.5:
        warnings.append("Walk-forward efficiency below 0.5: optimised parameters do not hold up on unseen data.")
    if not out["params_stable_across_folds"]:
        warnings.append("Best parameters change from fold to fold: the edge is not stable.")
    result = {
        "data_source": body.data_source,
        "data_class": data.data_class,
        "dataset_id": str(data.dataset_id) if data.dataset_id else None,
        "is_demo": data.data_class == "DEMO",
        "bar_count": len(candles),
        **out,
        "warnings": warnings,
    }
    cfg_doc = {"request": body.model_dump(mode="json", exclude={"csv", "save", "definition", "save_run"}),
               "engine_config": cfg_to_json(_config(body, db)[0]), "definition": defn.model_dump(mode="json")}
    res_sha = canonical_sha256({k: out[k] for k in ("folds", "oos_combined", "efficiency", "oos_equity_curve")})
    result["reproducibility"] = {"engine_version": ENGINE_VERSION, "data_sha256": data.sha256,
                                 "config_sha256": canonical_sha256(cfg_doc), "result_sha256": res_sha,
                                 "reproducible_from_storage": data.data_class in ("DEMO", "FIXTURE", "REAL")}
    result["id"] = None
    if body.save_run and data.data_class in ("DEMO", "FIXTURE", "REAL"):
        owner = get_or_create_owner(db)
        row = WalkForwardRun(user_id=owner.id, strategy_version_id=body.strategy_version_id, symbol=body.symbol,
                             timeframe=body.timeframe, dataset_id=data.dataset_id, data_class=data.data_class,
                             engine_version=ENGINE_VERSION, data_sha256=data.sha256,
                             config_sha256=result["reproducibility"]["config_sha256"],
                             result_sha256=res_sha, config=cfg_doc,
                             result={k: result[k] for k in ("folds", "oos_combined", "efficiency", "params_stable_across_folds",
                                                            "oos_final_equity", "oos_max_drawdown", "warnings")})
        db.add(row)
        db.commit()
        result["id"] = str(row.id)
    return result


@router.get("/walk-forward/runs")
def walk_forward_runs(db: Session = Depends(get_session), limit: int = 20) -> list[dict]:
    owner = get_or_create_owner(db)
    rows = db.scalars(select(WalkForwardRun).where(WalkForwardRun.user_id == owner.id).order_by(WalkForwardRun.created_at.desc())
                      .limit(min(limit, 100)))
    return [{"id": str(r.id), "created_at": r.created_at.isoformat(), "symbol": r.symbol, "timeframe": r.timeframe,
             "data_class": r.data_class, "engine_version": r.engine_version, "result_sha256": r.result_sha256,
             "efficiency": r.result.get("efficiency"), "oos_combined": r.result.get("oos_combined")} for r in rows]


@router.post("/walk-forward/runs/{run_id}/reproduce")
def walk_forward_reproduce(run_id: UUID, db: Session = Depends(get_session)) -> dict:
    owner = get_or_create_owner(db)
    r = db.get(WalkForwardRun, run_id)
    if r is None or r.user_id != owner.id:
        raise HTTPException(404, "walk-forward run not found")
    req = r.config["request"]
    if r.dataset_id:
        candles = load_candles(db, get_owned(db, r.dataset_id))
    elif r.data_class == "DEMO":
        candles = _demo_candles(req["symbol"], req["timeframe"], req["bars"])
    else:
        raise HTTPException(409, "NOT_REPRODUCIBLE")
    try:
        out = walk_forward(r.config["definition"], candles, cfg_from_json(r.config["engine_config"]),
                           {k: list(v) for k, v in req["grid"].items()}, req["objective"], req["min_trades"],
                           folds=req["folds"], train_ratio=req["train_ratio"])
    except OptimizationError as exc:
        raise HTTPException(422, str(exc)) from exc
    res_sha = canonical_sha256({k: out[k] for k in ("folds", "oos_combined", "efficiency", "oos_equity_curve")})
    data_sha = candles_sha256(candles)
    same_engine = r.engine_version == ENGINE_VERSION
    return {"run_id": str(run_id), "data_match": data_sha == r.data_sha256, "result_match": res_sha == r.result_sha256,
            "same_engine_version": same_engine,
            "reproducible": same_engine and data_sha == r.data_sha256 and res_sha == r.result_sha256,
            "result_sha256": {"then": r.result_sha256, "now": res_sha}}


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
            "data_class": r.data_class,
            "dataset_id": str(r.dataset_id) if r.dataset_id else None,
            "engine_version": r.engine_version,
            "result_sha256": r.result_sha256,
        }
        for r in rows
    ]


@router.post("/{run_id}/reproduce")
def reproduce(run_id: UUID, db: Session = Depends(get_session)) -> dict:
    """Re-run a stored backtest from its stored inputs and compare hashes. Nothing is overwritten."""
    owner = get_or_create_owner(db)
    run_row = db.get(BacktestRun, run_id)
    if run_row is None or run_row.user_id != owner.id:
        raise HTTPException(404, "backtest run not found")
    cfg_doc = run_row.config or {}
    if "engine_config" not in cfg_doc or not run_row.result_sha256:
        raise HTTPException(409, "NOT_REPRODUCIBLE: run was stored before reproducibility data was recorded")
    req = cfg_doc["request"]
    if run_row.dataset_id:
        ds = get_owned(db, run_row.dataset_id)
        candles = load_candles(db, ds)
    elif run_row.data_class == "DEMO":
        candles = _demo_candles(req["symbol"], req["timeframe"], req["bars"])
    else:
        raise HTTPException(409, f"NOT_REPRODUCIBLE: data class {run_row.data_class} was not stored")
    cfg = cfg_from_json(cfg_doc["engine_config"])
    defn = StrategyDefinition.model_validate(cfg_doc["definition"])
    summary = summarize(run_backtest(defn, candles, cfg), cfg, req["timeframe"])
    data_sha, res_sha = candles_sha256(candles), result_sha256(summary)
    db.add(
        AuditLog(
            user_id=owner.id,
            category="SYSTEM",
            action="backtest.reproduce",
            entity_type="backtest_run",
            entity_id=str(run_id),
            after={"result_sha256": res_sha, "matches": res_sha == run_row.result_sha256},
        )
    )
    db.commit()
    same_engine = run_row.engine_version == ENGINE_VERSION
    reasons = []
    if not same_engine:
        reasons.append(f"ENGINE_VERSION_CHANGED: stored with {run_row.engine_version}, this build is {ENGINE_VERSION}")
    if data_sha != run_row.data_sha256:
        reasons.append("DATA_CHANGED: stored candles no longer match the recorded hash")
    if res_sha != run_row.result_sha256:
        reasons.append("RESULT_CHANGED")
    return {
        "run_id": str(run_id),
        "data_class": run_row.data_class,
        "data_match": data_sha == run_row.data_sha256,
        "result_match": res_sha == run_row.result_sha256,
        "same_engine_version": same_engine,
        "reproducible": same_engine and data_sha == run_row.data_sha256 and res_sha == run_row.result_sha256,
        "reasons": reasons,
        "engine_version_then": run_row.engine_version,
        "engine_version_now": ENGINE_VERSION,
        "data_sha256": {"then": run_row.data_sha256, "now": data_sha},
        "result_sha256": {"then": run_row.result_sha256, "now": res_sha},
    }
