"""
多数据源日线拉取（DSA 风格）：按优先级依次尝试，直至成功。

默认链：tushare → akshare → baostock → adata（tushare 需配置 QLAB_TUSHARE_TOKEN，否则自动跳过）。
环境变量：`QLAB_BAR_SOURCE_CHAIN`，逗号分隔，例如 `tushare,akshare,baostock,adata`。
"""

from __future__ import annotations

import logging
from datetime import date
from typing import List, Tuple

import pandas as pd

from quant_lab.config import settings

logger = logging.getLogger(__name__)


def _normalize_stock_code(symbol: str) -> str:
    """延迟导入，避免与 adata_provider 循环依赖。"""
    from quant_lab.data.providers.adata_provider import normalize_adata_stock_code  # noqa: PLC0415

    return normalize_adata_stock_code(symbol)


class DataFetchError(RuntimeError):
    """所有数据源均失败。"""


def parse_bar_source_chain(raw: str | None) -> List[str]:
    if not raw or not str(raw).strip():
        return ["tushare", "akshare", "baostock", "adata"]
    parts = [p.strip().lower() for p in str(raw).split(",")]
    return [p for p in parts if p]


def _to_tushare_ts_code(code: str) -> str:
    """6 位 A 股代码 → Tushare ts_code（如 600519.SH）。"""
    if len(code) != 6 or not code.isdigit():
        raise ValueError(f"无效的 A 股代码: {code!r}")
    first = code[0]
    if first in ("6", "9"):
        return f"{code}.SH"
    if first in ("0", "3"):
        return f"{code}.SZ"
    if first in ("4", "8"):
        return f"{code}.BJ"
    return f"{code}.SZ"


def _fetch_tushare(symbol: str, start: date, end: date) -> pd.DataFrame:
    """Tushare Pro `daily`；vol 为手，转为股（×100）与其它源口径对齐。"""
    token = settings.tushare_token
    if not token or not str(token).strip():
        raise RuntimeError("未配置 QLAB_TUSHARE_TOKEN")

    try:
        import tushare as ts  # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError("未安装 tushare，请 pip install tushare") from exc

    code = _normalize_stock_code(symbol)
    ts_code = _to_tushare_ts_code(code)
    pro = ts.pro_api(str(token).strip())
    df = pro.daily(
        ts_code=ts_code,
        start_date=start.strftime("%Y%m%d"),
        end_date=end.strftime("%Y%m%d"),
    )
    if df is None or getattr(df, "empty", True):
        raise ValueError("tushare pro.daily 返回空表")

    df = df.sort_values("trade_date").reset_index(drop=True)
    out = pd.DataFrame(
        {
            "trade_date": df["trade_date"].astype(str),
            "open": pd.to_numeric(df["open"], errors="coerce"),
            "high": pd.to_numeric(df["high"], errors="coerce"),
            "low": pd.to_numeric(df["low"], errors="coerce"),
            "close": pd.to_numeric(df["close"], errors="coerce"),
            "volume": pd.to_numeric(df["vol"], errors="coerce") * 100.0,
        }
    )
    return out


def _to_baostock_code(code: str) -> str:
    """6 位 A 股代码 → baostock 证券代码（sh./sz./bj.）。"""
    if len(code) != 6 or not code.isdigit():
        raise ValueError(f"无效的 A 股代码: {code!r}")
    first = code[0]
    if first == "6":
        return f"sh.{code}"
    if first in ("0", "3"):
        return f"sz.{code}"
    if first in ("4", "8"):
        return f"bj.{code}"
    # 上交所 B 股等（如 900xxx）
    if first == "9":
        return f"sh.{code}"
    return f"sz.{code}"


def _fetch_akshare(symbol: str, start: date, end: date) -> pd.DataFrame:
    try:
        import akshare as ak  # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError("未安装 akshare，请 pip install akshare") from exc

    code = _normalize_stock_code(symbol)
    df = ak.stock_zh_a_hist(
        symbol=code,
        period="daily",
        start_date=start.strftime("%Y%m%d"),
        end_date=end.strftime("%Y%m%d"),
        adjust="qfq",
    )
    if df is None or getattr(df, "empty", True):
        raise ValueError("akshare 返回空表")

    rename = {}
    if "日期" in df.columns:
        rename["日期"] = "trade_date"
    if "开盘" in df.columns:
        rename["开盘"] = "open"
    if "收盘" in df.columns:
        rename["收盘"] = "close"
    if "最高" in df.columns:
        rename["最高"] = "high"
    if "最低" in df.columns:
        rename["最低"] = "low"
    if "成交量" in df.columns:
        rename["成交量"] = "volume"
    out = df.rename(columns=rename)
    if "trade_date" not in out.columns:
        raise ValueError(f"akshare 列无法映射: {list(df.columns)}")
    return out


def _fetch_baostock(symbol: str, start: date, end: date) -> pd.DataFrame:
    try:
        import baostock as bs  # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError("未安装 baostock，请 pip install baostock") from exc

    code = _normalize_stock_code(symbol)
    bs_code = _to_baostock_code(code)
    lg = bs.login()
    if lg.error_code != "0":
        raise RuntimeError(f"baostock 登录失败: {lg.error_msg}")
    rows: List[list] = []
    try:
        rs = bs.query_history_k_data_plus(
            bs_code,
            "date,open,high,low,close,volume",
            start_date=start.strftime("%Y-%m-%d"),
            end_date=end.strftime("%Y-%m-%d"),
            frequency="d",
            adjustflag="3",
        )
        if rs.error_code != "0":
            raise RuntimeError(rs.error_msg)
        while rs.error_code == "0" and rs.next():
            rows.append(rs.get_row_data())
    finally:
        bs.logout()

    if not rows:
        raise ValueError("baostock 返回空表")
    cols = ["date", "open", "high", "low", "close", "volume"]
    df = pd.DataFrame(rows, columns=cols)
    df = df.rename(columns={"date": "trade_date"})
    return df


def fetch_daily_bars_chain(
    symbol: str,
    start: date,
    end: date,
    chain: List[str] | None = None,
) -> Tuple[pd.DataFrame, str]:
    """
    按链依次拉取日线原始表（列名需经 AdataProvider._normalize 处理）。

    Returns:
        (raw_df, source_name)
    """
    sources = chain if chain is not None else parse_bar_source_chain(settings.bar_source_chain)
    errors: List[Tuple[str, str]] = []

    for name in sources:
        try:
            if name == "tushare":
                tok = settings.tushare_token
                if not tok or not str(tok).strip():
                    logger.warning(
                        "数据源 tushare 跳过：未配置 QLAB_TUSHARE_TOKEN（可在 .env 中设置）"
                    )
                    errors.append((name, "skipped_no_token"))
                    continue
                df = _fetch_tushare(symbol, start, end)
            elif name == "akshare":
                df = _fetch_akshare(symbol, start, end)
            elif name == "baostock":
                df = _fetch_baostock(symbol, start, end)
            elif name == "adata":
                # 延迟导入，避免与 adata_provider 顶层循环依赖
                from quant_lab.data.providers.adata_provider import fetch_adata_raw  # noqa: PLC0415

                df = fetch_adata_raw(symbol, start, end)
            else:
                logger.warning("未知的 bar 数据源，已跳过: %s", name)
                continue

            if df is not None and not getattr(df, "empty", True):
                logger.info(
                    "日线数据源成功: %s symbol=%s %s..%s shape=%s",
                    name,
                    symbol,
                    start,
                    end,
                    getattr(df, "shape", None),
                )
                return df, name
            errors.append((name, "empty"))
            logger.warning("数据源 %s 返回空表 symbol=%s", name, symbol)
        except Exception as exc:  # noqa: BLE001 — 故障切换需吞并记录
            errors.append((name, str(exc)))
            logger.warning("数据源 %s 失败: %s", name, exc)

    raise DataFetchError(
        f"全部日线数据源失败 symbol={symbol!r} {start}..{end}; 尝试记录: {errors}"
    )


# 兼容仅需要「是否在链中启用 adata」的工具函数
def chain_uses_adata(chain: List[str] | None = None) -> bool:
    ch = chain if chain is not None else parse_bar_source_chain(settings.bar_source_chain)
    return "adata" in ch
