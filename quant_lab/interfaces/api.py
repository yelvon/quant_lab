from __future__ import annotations

from quant_lab.net_env import ensure_eastmoney_no_proxy

ensure_eastmoney_no_proxy()

import json
import logging
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Iterator, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from quant_lab.app import build_engine, build_strategy_registry
from quant_lab.config import settings
from quant_lab.core.contracts import BacktestRequest
from quant_lab.research.walk_forward import iter_walk_forward_windows
from quant_lab.services.bar_sync import BarSyncService, list_trade_dates
from quant_lab.services.sync_inventory import list_sync_inventory
from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository

logger = logging.getLogger("quant_lab.api")

if settings.log_json:

    class _JsonFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            payload = {
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
            if hasattr(record, "request_id"):
                payload["request_id"] = getattr(record, "request_id", "")
            return json.dumps(payload, ensure_ascii=False)

    _h = logging.StreamHandler()
    _h.setFormatter(_JsonFormatter())
    root = logging.getLogger()
    if not any(isinstance(x.formatter, _JsonFormatter) for x in root.handlers if x.formatter):
        root.addHandler(_h)


def _cors_allow_origins() -> list[str]:
    raw = settings.cors_origins
    if raw is None or str(raw).strip() == "":
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    s = str(raw).strip()
    if s == "*":
        return ["*"]
    return [x.strip() for x in s.split(",") if x.strip()]


class _RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response


class _ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if settings.api_key and request.url.path.startswith("/api"):
            if request.headers.get("x-api-key") != settings.api_key:
                return JSONResponse(
                    status_code=401, content={"detail": "Invalid or missing X-API-Key"}
                )
        return await call_next(request)


app = FastAPI(title="Quant Lab API", version="0.1.0")
app.add_middleware(_RequestIdMiddleware)
app.add_middleware(_ApiKeyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_allow_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = build_engine()
registry = build_strategy_registry()
repository = SqlAlchemyResultRepository(settings.database_url)
sync_service = BarSyncService(repository.engine)


class BacktestRunRequest(BaseModel):
    strategy: str = Field(default="ma_cross")
    symbol: str
    start: date
    end: date
    initial_cash: float = Field(default=1_000_000.0)
    commission_rate: float = Field(default=0.0003, description="手续费率，如 0.0003=万三")
    slippage_bps: float = Field(default=5.0, description="滑点（基点）")
    stamp_duty_rate_sell: float = Field(
        default_factory=lambda: float(settings.default_stamp_duty_rate_sell),
        description="卖出单边印花税比例，如 0.0005",
    )
    min_commission: float = Field(
        default_factory=lambda: float(settings.default_min_commission),
        description="单笔佣金下限（元）；0 表示不启用",
    )
    t1_rules: bool = Field(
        default_factory=lambda: bool(settings.default_t1_rules),
        description="A 股 T+1：当日买入份额当日不可卖",
    )
    position_ratio: float = Field(default=0.3, ge=0.01, le=1.0, description="最大仓位比例，用于风控与下单手数")
    short_window: int = Field(default=5, ge=2)
    long_window: int = Field(default=20, ge=3)
    stop_loss_pct: Optional[float] = Field(
        default=None, description="止损比例，如 0.05 表示亏损 5% 强制卖出"
    )
    take_profit_pct: Optional[float] = Field(
        default=None, description="止盈比例，如 0.15 表示盈利 15% 强制卖出"
    )

    @model_validator(mode="after")
    def long_gt_short(self) -> BacktestRunRequest:
        if self.long_window <= self.short_window:
            raise ValueError("long_window 必须大于 short_window")
        return self


class PortfolioLeg(BaseModel):
    symbol: str
    weight: float = Field(ge=0.0, description="相对权重，将归一化")


class PortfolioBacktestRequest(BaseModel):
    legs: list[PortfolioLeg] = Field(min_length=1)
    start: date
    end: date
    strategy: str = Field(default="ma_cross")
    initial_cash: float = Field(default=1_000_000.0)
    commission_rate: float = Field(default=0.0003)
    slippage_bps: float = Field(default=5.0)
    stamp_duty_rate_sell: float = Field(
        default_factory=lambda: float(settings.default_stamp_duty_rate_sell)
    )
    min_commission: float = Field(
        default_factory=lambda: float(settings.default_min_commission)
    )
    t1_rules: bool = Field(default_factory=lambda: bool(settings.default_t1_rules))
    position_ratio: float = Field(default=0.3, ge=0.01, le=1.0)
    short_window: int = Field(default=5, ge=2)
    long_window: int = Field(default=20, ge=3)
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None

    @model_validator(mode="after")
    def validate_legs_and_windows(self) -> PortfolioBacktestRequest:
        if self.long_window <= self.short_window:
            raise ValueError("long_window 必须大于 short_window")
        if sum(max(0.0, leg.weight) for leg in self.legs) <= 0:
            raise ValueError("至少一条 leg 的 weight 须为正")
        return self


class SyncBarsRequest(BaseModel):
    symbol: str
    timeframe: str = Field(default="1d")
    start: date
    end: date


class ClearFailedRequest(BaseModel):
    symbol: str
    timeframe: str = Field(default="1d")
    dates: Optional[List[date]] = None
    all_failed_in_range: bool = False
    start: Optional[date] = None
    end: Optional[date] = None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/backtests")
def run_backtest(payload: BacktestRunRequest) -> dict[str, object]:
    strategy = registry.create(
        payload.strategy,
        short_window=payload.short_window,
        long_window=payload.long_window,
    )
    req = BacktestRequest(
        strategy_name=payload.strategy,
        symbol=payload.symbol,
        start=payload.start,
        end=payload.end,
        timeframe="1d",
        initial_cash=payload.initial_cash,
        commission_rate=payload.commission_rate,
        slippage_bps=payload.slippage_bps,
        stamp_duty_rate_sell=payload.stamp_duty_rate_sell,
        min_commission=payload.min_commission,
        t1_rules=payload.t1_rules,
        position_ratio=payload.position_ratio,
        short_window=payload.short_window,
        long_window=payload.long_window,
        stop_loss_pct=payload.stop_loss_pct,
        take_profit_pct=payload.take_profit_pct,
    )
    try:
        result = engine.run(req, strategy)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    logger.info(
        "backtest_done run_id=%s symbol=%s trades=%d",
        result.run_id,
        result.symbol,
        len(result.trades),
    )
    return {
        "run_id": result.run_id,
        "symbol": result.symbol,
        "total_return": result.total_return,
        "annual_return": result.annual_return,
        "max_drawdown": result.max_drawdown,
        "sharpe": result.sharpe,
        "trades": len(result.trades),
        "win_rate": result.win_rate,
        "profit_factor": result.profit_factor,
        "avg_holding_days": result.avg_holding_days,
        "win_count": result.win_count,
        "lose_count": result.lose_count,
    }


@app.post("/api/v1/backtests/portfolio")
def run_portfolio_backtest(payload: PortfolioBacktestRequest) -> dict[str, object]:
    """多标的各跑一条单标的回测，按权重分配初始资金，合并净值曲线（日期交集）。"""
    wsum = sum(max(0.0, leg.weight) for leg in payload.legs)
    if wsum <= 0:
        raise HTTPException(status_code=400, detail="权重和须为正")
    results: list[tuple[str, object]] = []
    combined: dict[str, float] | None = None
    for leg in payload.legs:
        w = max(0.0, leg.weight) / wsum
        if w <= 0:
            continue
        strat = registry.create(
            payload.strategy,
            short_window=payload.short_window,
            long_window=payload.long_window,
        )
        req = BacktestRequest(
            strategy_name=payload.strategy,
            symbol=leg.symbol,
            start=payload.start,
            end=payload.end,
            timeframe="1d",
            initial_cash=payload.initial_cash * w,
            commission_rate=payload.commission_rate,
            slippage_bps=payload.slippage_bps,
            stamp_duty_rate_sell=payload.stamp_duty_rate_sell,
            min_commission=payload.min_commission,
            t1_rules=payload.t1_rules,
            position_ratio=payload.position_ratio,
            short_window=payload.short_window,
            long_window=payload.long_window,
            stop_loss_pct=payload.stop_loss_pct,
            take_profit_pct=payload.take_profit_pct,
        )
        try:
            r = engine.run(req, strat)
        except ValueError as exc:
            raise HTTPException(
                status_code=422, detail=f"{leg.symbol}: {exc}"
            ) from exc
        results.append(
            (
                leg.symbol,
                {
                    "run_id": r.run_id,
                    "total_return": r.total_return,
                    "trades": len(r.trades),
                },
            )
        )
        m = defaultdict(float)
        for t, eq in r.equity_curve:
            m[t] += float(eq)
        if combined is None:
            combined = dict(m)
        else:
            keys = set(combined) & set(m)
            combined = {k: combined[k] + m[k] for k in sorted(keys)}

    if combined is None:
        raise HTTPException(status_code=400, detail="无有效标的")
    curve = sorted(combined.items(), key=lambda x: x[0])
    return {
        "legs": [{"symbol": s, **meta} for s, meta in results],
        "equity_curve": [[t, v] for t, v in curve],
        "note": "组合曲线为各子账户绝对净值按日相加；绩效指标请客户端或后续版本基于曲线重算。",
    }


@app.get("/api/v1/research/walk-forward-windows")
def walk_forward_windows(
    start: date, end: date, train_len: int, test_len: int
) -> dict[str, object]:
    td = list_trade_dates(start, end)
    wins = [
        {
            "train_start": w.train_start.isoformat(),
            "train_end": w.train_end.isoformat(),
            "test_start": w.test_start.isoformat(),
            "test_end": w.test_end.isoformat(),
        }
        for w in iter_walk_forward_windows(td, train_len, test_len)
    ]
    return {"trade_days": len(td), "windows": wins}


@app.get("/api/v1/backtests/{run_id}")
def get_backtest(run_id: str) -> dict[str, object]:
    result = repository.get(run_id)
    if result is None:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    return {
        "run_id": result.run_id,
        "symbol": result.symbol,
        "metrics": {
            "total_return": result.total_return,
            "annual_return": result.annual_return,
            "max_drawdown": result.max_drawdown,
            "sharpe": result.sharpe,
            "win_rate": result.win_rate,
            "profit_factor": result.profit_factor,
            "avg_holding_days": result.avg_holding_days,
            "win_count": result.win_count,
            "lose_count": result.lose_count,
        },
        "equity_curve": result.equity_curve,
        "drawdown_curve": result.drawdown_curve,
        "monthly_returns": result.monthly_returns,
        "trades": [
            {
                "symbol": t.symbol,
                "side": t.side.value,
                "quantity": t.quantity,
                "price": t.price,
                "commission": t.commission,
                "traded_at": t.traded_at.isoformat(),
            }
            for t in result.trades
        ],
    }


def _sync_ndjson_stream(payload: SyncBarsRequest) -> StreamingResponse:
    def gen() -> Iterator[bytes]:
        for ev in sync_service.iter_sync_range(
            payload.symbol,
            payload.timeframe,
            payload.start,
            payload.end,
        ):
            line = json.dumps(ev, ensure_ascii=False, default=str) + "\n"
            yield line.encode("utf-8")

    return StreamingResponse(gen(), media_type="application/x-ndjson")


@app.post("/api/v1/sync/bars")
def sync_bars(payload: SyncBarsRequest) -> dict[str, object]:
    summary = sync_service.sync_range(
        payload.symbol,
        payload.timeframe,
        payload.start,
        payload.end,
    )
    return {
        "symbol": payload.symbol,
        "timeframe": payload.timeframe,
        "processed": summary.processed,
        "skipped_complete": summary.skipped_complete,
        "succeeded": summary.succeeded,
        "failed": summary.failed,
    }


@app.post("/api/v1/sync/bars/stream")
def sync_bars_stream(payload: SyncBarsRequest) -> StreamingResponse:
    """NDJSON 流：start → 多条 progress → done；用于前端展示进度。"""
    return _sync_ndjson_stream(payload)


@app.get("/api/v1/sync/bars/status")
def sync_bars_status(
    symbol: str, timeframe: str, start: date, end: date
) -> dict[str, object]:
    rows = sync_service.status_rows(symbol, timeframe, start, end)
    return {"rows": rows}


@app.get("/api/v1/sync/data-quality")
def sync_data_quality(
    symbol: str, timeframe: str, start: date, end: date
) -> dict[str, object]:
    return sync_service.data_quality_report(symbol, timeframe, start, end)


@app.get("/api/v1/sync/inventory")
def sync_inventory() -> dict[str, object]:
    """已落库 K 线汇总：代码、简称、周期、库内起止日、区间内交易日总数、已同步天数。"""
    items = list_sync_inventory(repository.engine)
    return {"items": items}


@app.post("/api/v1/sync/bars/retry")
def sync_bars_retry(payload: SyncBarsRequest) -> dict[str, object]:
    summary = sync_service.sync_range(
        payload.symbol,
        payload.timeframe,
        payload.start,
        payload.end,
    )
    return {
        "symbol": payload.symbol,
        "timeframe": payload.timeframe,
        "processed": summary.processed,
        "skipped_complete": summary.skipped_complete,
        "succeeded": summary.succeeded,
        "failed": summary.failed,
    }


@app.post("/api/v1/sync/bars/retry/stream")
def sync_bars_retry_stream(payload: SyncBarsRequest) -> StreamingResponse:
    """与「开始同步」相同逻辑（已完整日会跳过），流式返回进度。"""
    return _sync_ndjson_stream(payload)


@app.post("/api/v1/sync/bars/clear-failed")
def sync_bars_clear_failed(payload: ClearFailedRequest) -> dict[str, int]:
    if payload.all_failed_in_range:
        if payload.start is None or payload.end is None:
            raise HTTPException(
                status_code=400, detail="all_failed_in_range 时需同时提供 start 与 end"
            )
        ds, db = sync_service.clear_failed(
            payload.symbol,
            payload.timeframe,
            None,
            all_failed_in_range=True,
            start=payload.start,
            end=payload.end,
        )
    elif payload.dates:
        ds, db = sync_service.clear_failed(
            payload.symbol,
            payload.timeframe,
            payload.dates,
            all_failed_in_range=False,
            start=None,
            end=None,
        )
    else:
        raise HTTPException(
            status_code=400, detail="请提供 dates 或 all_failed_in_range=true 与区间"
        )
    return {"deleted_status": ds, "deleted_bars": db}


_dist = settings.static_web_dist
if not _dist.is_absolute():
    _dist = Path.cwd() / _dist
if settings.serve_static and _dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="web")
