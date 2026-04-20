"""回测专用：仅从本地库 `sync_bar_days` 读取已同步 K 线，不请求 adata。"""

from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import and_, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from quant_lab.data.providers.adata_provider import AdataProvider
from quant_lab.data.providers.base import MarketDataProvider
from quant_lab.services.bar_sync import list_trade_dates
from quant_lab.storage.sqlalchemy_repo import SyncBarDayModel

_REQ = AdataProvider.REQUIRED_COLUMNS


class LocalDbBarProvider(MarketDataProvider):
    """使用同步任务写入的 `sync_bar_days`；区间内须覆盖全部交易日。"""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def get_bars(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame:
        if timeframe != "1d":
            raise ValueError("LocalDbBarProvider 当前仅支持 1d 日线")

        trade_days = list_trade_dates(start, end)
        if not trade_days:
            raise ValueError("所选区间内无交易日，请检查起止日期")

        with Session(self._engine) as session:
            rows = session.execute(
                select(SyncBarDayModel).where(
                    and_(
                        SyncBarDayModel.symbol == symbol,
                        SyncBarDayModel.timeframe == timeframe,
                        SyncBarDayModel.trade_date >= start,
                        SyncBarDayModel.trade_date <= end,
                    )
                ).order_by(SyncBarDayModel.trade_date)
            ).scalars().all()

        by_date: dict[date, SyncBarDayModel] = {r.trade_date: r for r in rows}
        missing = [d for d in trade_days if d not in by_date]
        if missing:
            sample = ", ".join(x.isoformat() for x in missing[:5])
            more = f" 等共 {len(missing)} 日" if len(missing) > 5 else ""
            raise ValueError(
                "本地数据库缺少行情（请先在「同步」页对同一代码与区间拉取 adata）："
                f"{sample}{more}"
            )

        records = []
        for d in trade_days:
            r = by_date[d]
            records.append(
                {
                    "datetime": pd.Timestamp(d),
                    "open": float(r.open),
                    "high": float(r.high),
                    "low": float(r.low),
                    "close": float(r.close),
                    "volume": float(r.volume),
                }
            )
        df = pd.DataFrame(records)
        return _validate_ohlcv(df)


def _validate_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    """与 `AdataProvider._validate` 行为一致。"""
    missing = [col for col in _REQ if col not in df.columns]
    if missing:
        raise ValueError(f"数据缺少必要字段: {missing}")

    out = df.copy()
    out["datetime"] = pd.to_datetime(out["datetime"])
    for col in ["open", "high", "low", "close", "volume"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out = out.dropna(subset=["datetime", "open", "high", "low", "close"])
    out = out.sort_values("datetime").drop_duplicates(subset=["datetime"]).reset_index(drop=True)

    if out.empty:
        raise ValueError("标准化后无可用 K 线数据")
    if (out["low"] > out["high"]).any():
        raise ValueError("检测到异常数据: low > high")
    return out[_REQ]
