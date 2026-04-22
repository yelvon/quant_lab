from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Callable

import pandas as pd

from quant_lab.data.cache import ParquetCache
from quant_lab.data.providers.base import MarketDataProvider

logger = logging.getLogger(__name__)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | adata_provider | %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def fetch_adata_raw(symbol: str, start: date, end: date) -> pd.DataFrame:
    """
    仅通过 adata（东财 + 可选百度回退）拉取日线原始 DataFrame。
    供多数据源链最后一档或其它模块复用。
    """
    try:
        import adata
    except ImportError as exc:
        logger.exception("未安装 adata")
        raise RuntimeError("未安装 adata，请先执行 pip install adata") from exc

    code = normalize_adata_stock_code(symbol)
    if code != symbol.strip():
        logger.info(
            "adata 请求将使用规范化代码: 输入=%r -> stock_code=%r（与 adata README 6 位一致）",
            symbol,
            code,
        )
    req_start, req_end = start, end
    if start == end:
        req_end = start + timedelta(days=45)
        logger.info(
            "单日拉取扩展请求区间 %s..%s（避免东财 beg==end 空表）",
            req_start.isoformat(),
            req_end.isoformat(),
        )
    sd = req_start.strftime("%Y-%m-%d")
    ed = req_end.strftime("%Y-%m-%d")

    if hasattr(adata.stock.market, "get_market"):
        logger.info(
            "调用 adata.stock.market.get_market(stock_code=%r, start_date=%r, end_date=%r, k_type=1, adjust_type=1)",
            code,
            sd,
            ed,
        )
        try:
            raw = adata.stock.market.get_market(
                stock_code=code,
                start_date=sd,
                end_date=ed,
                k_type=1,
                adjust_type=1,
            )
        except Exception:
            logger.exception(
                "adata.get_market 抛错 输入=%r stock_code=%r %s..%s",
                symbol,
                code,
                sd,
                ed,
            )
            raise
        shape = getattr(raw, "shape", None)
        cols = list(raw.columns) if raw is not None and hasattr(raw, "columns") else None
        logger.info(
            "adata.get_market 返回 shape=%s columns=%s",
            shape,
            cols[:20] if cols else None,
        )
        if raw is None or (hasattr(raw, "empty") and raw.empty):
            logger.warning(
                "东财 get_market 空表: stock_code=%r 区间=%s..%s；"
                "将按 adata 其它接口惯例尝试百度备用源。",
                code,
                sd,
                ed,
            )
            try:
                from adata.stock.market.stock_market.stock_market_baidu import (
                    StockMarketBaiDu,
                )

                raw_bd = StockMarketBaiDu().get_market(
                    stock_code=code,
                    start_date=sd,
                    end_date=ed,
                    k_type=1,
                    adjust_type=1,
                )
                if raw_bd is not None and not getattr(raw_bd, "empty", True):
                    logger.info(
                        "百度备用源返回 shape=%s（adata 源码中分时/五档等对主源为空时的回退思路）",
                        getattr(raw_bd, "shape", None),
                    )
                    return raw_bd
                logger.warning("百度备用源仍为空")
            except Exception as exc:
                logger.warning("百度备用源调用失败: %s", exc)
        return raw

    if hasattr(adata.stock.market, "daily"):
        logger.info(
            "调用 adata.stock.market.daily(symbol=%r, start_date=%r, end_date=%r)",
            code,
            sd,
            ed,
        )
        try:
            raw = adata.stock.market.daily(
                symbol=code,
                start_date=sd,
                end_date=ed,
            )
        except Exception:
            logger.exception(
                "adata.daily 抛错 输入=%r code=%r %s..%s",
                symbol,
                code,
                sd,
                ed,
            )
            raise
        logger.info(
            "adata.daily 返回 shape=%s",
            getattr(raw, "shape", None),
        )
        if raw is None or (hasattr(raw, "empty") and raw.empty):
            logger.warning(
                "adata.daily 返回空表: symbol=%r code=%r 区间=%s..%s",
                symbol,
                code,
                sd,
                ed,
            )
        return raw

    logger.error("当前 adata 版本未找到 get_market / daily")
    raise RuntimeError("当前 adata 版本未找到可用的日线接口，请检查版本与文档")


def normalize_adata_stock_code(symbol: str) -> str:
    """
    adata `stock.market.get_market` 要求 **6 位数字** `stock_code`（见官方 README 示例）。
    东方财富底层 `secid` 为 ``{0|1}.{stock_code}``，若传入 ``600000.SH`` 会得到非法 ``1.600000.SH``，
    接口常返回空表。

    本函数将 ``600000.SH`` / ``000001.SZ`` 等规范为 ``600000`` / ``000001``。
    """
    s = symbol.strip().upper()
    if "." in s:
        head = s.split(".", 1)[0]
        if head.isdigit() and len(head) == 6:
            return head
    if re.fullmatch(r"\d{6}", s):
        return s
    found = re.findall(r"\d{6}", s)
    if found:
        return found[0]
    return s.strip()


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
                logger.debug(
                    "命中 Parquet 缓存 symbol=%s timeframe=%s %s..%s",
                    symbol,
                    timeframe,
                    start,
                    end,
                )
                return self._validate(cached.copy())

        raw = self._fetch(symbol, start, end)
        normalized = self._normalize(raw)
        validated = self._validate(normalized)
        # 上游可能为绕过接口限制而多拉了几个日历日，这里裁回请求区间再落盘
        validated = validated[
            (validated["datetime"].dt.date >= start) & (validated["datetime"].dt.date <= end)
        ].reset_index(drop=True)

        if self.cache:
            self.cache.save(symbol, timeframe, start, end, validated)
        return validated

    def _fetch(self, symbol: str, start: date, end: date) -> pd.DataFrame:
        if self._fetcher is not None:
            logger.info(
                "使用自定义 fetcher symbol=%s start=%s end=%s",
                symbol,
                start,
                end,
            )
            return self._fetcher(symbol, start, end)

        # DSA 风格：多数据源按 QLAB_BAR_SOURCE_CHAIN 依次尝试，末档为 adata
        from quant_lab.data.providers.multi_source_daily import fetch_daily_bars_chain

        raw, src = fetch_daily_bars_chain(symbol, start, end)
        logger.info("日线原始数据来自: %s", src)
        return raw

    def _normalize(self, df: pd.DataFrame) -> pd.DataFrame:
        if df is None or df.empty:
            logger.warning("_normalize: 输入 DataFrame 为空，即将抛出「adata 返回空数据」")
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
        logger.debug(
            "_normalize: 重命名后列=%s",
            list(normalized.columns),
        )
        if "datetime" not in normalized.columns and normalized.index.name is not None:
            normalized = normalized.reset_index()
            normalized = normalized.rename(columns={normalized.columns[0]: "datetime"})
        if "datetime" not in normalized.columns:
            logger.warning(
                "_normalize: 仍无 datetime 列，当前列=%s",
                list(normalized.columns),
            )
        return normalized

    def _validate(self, df: pd.DataFrame) -> pd.DataFrame:
        missing = [col for col in self.REQUIRED_COLUMNS if col not in df.columns]
        if missing:
            logger.warning("_validate: 缺少列 %s，当前列=%s", missing, list(df.columns))
            raise ValueError(f"数据缺少必要字段: {missing}")

        df["datetime"] = pd.to_datetime(df["datetime"])
        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df = df.dropna(subset=["datetime", "open", "high", "low", "close"])
        df = df.sort_values("datetime").drop_duplicates(subset=["datetime"]).reset_index(drop=True)

        if df.empty:
            logger.warning("_validate: 清洗后无行（可能全为 NaN）")
            raise ValueError("标准化后无可用 K 线数据")
        if (df["low"] > df["high"]).any():
            logger.warning("_validate: 存在 low > high 行")
            raise ValueError("检测到异常数据: low > high")
        return df[self.REQUIRED_COLUMNS]
