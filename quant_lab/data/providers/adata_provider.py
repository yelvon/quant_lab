from __future__ import annotations

from datetime import date
from typing import Callable

import pandas as pd

from quant_lab.data.cache import ParquetCache
from quant_lab.data.providers.base import MarketDataProvider


class AdataProvider(MarketDataProvider):
    REQUIRED_COLUMNS = ["datetime", "open", "high", "low", "close", "volume"]

    def __init__(
        self,
        cache: ParquetCache | None = None,
        fetcher: Callable[[str, date, date], pd.DataFrame] | None = None,
    ) -> None:
        self.cache = cache
        self._fetcher = fetcher

    def get_bars(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame:
        if timeframe != "1d":
            raise ValueError("AdataProvider MVP 阶段仅支持 1d 日线")

        if self.cache:
            cached = self.cache.load(symbol, timeframe, start, end)
            if cached is not None and not cached.empty:
                return self._validate(cached.copy())

        raw = self._fetch(symbol, start, end)
        normalized = self._normalize(raw)
        validated = self._validate(normalized)

        if self.cache:
            self.cache.save(symbol, timeframe, start, end, validated)
        return validated

    def _fetch(self, symbol: str, start: date, end: date) -> pd.DataFrame:
        if self._fetcher is not None:
            return self._fetcher(symbol, start, end)

        try:
            import adata
        except ImportError as exc:
            raise RuntimeError("未安装 adata，请先执行 pip install adata") from exc

        # adata 不同版本 API 可能存在命名差异，这里做兼容尝试。
        if hasattr(adata.stock.market, "get_market"):
            return adata.stock.market.get_market(
                stock_code=symbol,
                start_date=start.strftime("%Y-%m-%d"),
                end_date=end.strftime("%Y-%m-%d"),
                k_type=1,
                adjust_type=1,
            )
        if hasattr(adata.stock.market, "daily"):
            return adata.stock.market.daily(
                symbol=symbol,
                start_date=start.strftime("%Y-%m-%d"),
                end_date=end.strftime("%Y-%m-%d"),
            )
        raise RuntimeError("当前 adata 版本未找到可用的日线接口，请检查版本与文档")

    def _normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            raise ValueError("adata 返回空数据")

        mapping = {
            "trade_date": "datetime",
            "date": "datetime",
            "time": "datetime",
            "open_price": "open",
            "high_price": "high",
            "low_price": "low",
            "close_price": "close",
            "vol": "volume",
            "成交量": "volume",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "日期": "datetime",
        }
        normalized = df.rename(columns={k: v for k, v in mapping.items() if k in df.columns}).copy()
        if "datetime" not in normalized.columns and normalized.index.name is not None:
            normalized = normalized.reset_index()
            normalized = normalized.rename(columns={normalized.columns[0]: "datetime"})
        return normalized

    def _validate(self, df: pd.DataFrame) -> pd.DataFrame:
        missing = [col for col in self.REQUIRED_COLUMNS if col not in df.columns]
        if missing:
            raise ValueError(f"数据缺少必要字段: {missing}")

        df["datetime"] = pd.to_datetime(df["datetime"])
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["datetime", "open", "high", "low", "close"])
        df = df.sort_values("datetime").drop_duplicates(subset=["datetime"]).reset_index(drop=True)

        if df.empty:
            raise ValueError("标准化后无可用 K 线数据")
        if (df["low"] > df["high"]).any():
            raise ValueError("检测到异常数据: low > high")
        return df[self.REQUIRED_COLUMNS]
