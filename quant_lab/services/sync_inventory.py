"""已同步行情汇总：按本地库 `sync_bar_days` 聚合，名称来自 adata `all_code`。"""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from quant_lab.data.providers.adata_provider import normalize_adata_stock_code
from quant_lab.services.bar_sync import list_trade_dates
from quant_lab.storage.sqlalchemy_repo import SyncBarDayModel

logger = logging.getLogger(__name__)

_code_to_name: Optional[dict[str, str]] = None


def _load_code_to_short_name() -> dict[str, str]:
    """从 adata 拉全市场代码表，建立 6 位代码 -> 简称。"""
    try:
        import adata

        df = adata.stock.info.all_code()
        codes = df["stock_code"].astype(str).str.zfill(6)
        names = df["short_name"].astype(str)
        return dict(zip(codes, names))
    except Exception as exc:
        logger.warning("加载 adata 证券简称失败，名称列将留空: %s", exc)
        return {}


def short_name_for_symbol(symbol: str) -> str:
    """根据用户输入的 symbol（可带 .SH）查简称。"""
    global _code_to_name
    if _code_to_name is None:
        _code_to_name = _load_code_to_short_name()
    code = normalize_adata_stock_code(symbol)
    return _code_to_name.get(code, "")


def list_sync_inventory(engine: Engine) -> list[dict[str, Any]]:
    """
    对已落库 K 线按 (symbol, timeframe) 聚合：
    - 起止日期：库内该标的实际最小/最大 trade_date
    - total_trade_days：上述区间内 A 股交易日数（日历口径）
    - synced_days：库内已有日线条数（与「已成功写入 K 线」的天数一致）
    """
    global _code_to_name
    if _code_to_name is None:
        _code_to_name = _load_code_to_short_name()

    with Session(engine) as session:
        q = (
            select(
                SyncBarDayModel.symbol,
                SyncBarDayModel.timeframe,
                func.min(SyncBarDayModel.trade_date).label("dmin"),
                func.max(SyncBarDayModel.trade_date).label("dmax"),
                func.count().label("synced_days"),
            )
            .group_by(SyncBarDayModel.symbol, SyncBarDayModel.timeframe)
            .order_by(SyncBarDayModel.symbol, SyncBarDayModel.timeframe)
        )
        rows = session.execute(q).all()

    out: list[dict[str, Any]] = []
    for symbol, timeframe, dmin, dmax, synced_days in rows:
        total_td = len(list_trade_dates(dmin, dmax)) if dmin and dmax else 0
        code = normalize_adata_stock_code(symbol)
        name = _code_to_name.get(code, "") if _code_to_name else ""
        out.append(
            {
                "symbol": symbol,
                "short_name": name,
                "timeframe": timeframe,
                "start": dmin.isoformat() if dmin else None,
                "end": dmax.isoformat() if dmax else None,
                "total_trade_days": total_td,
                "synced_days": int(synced_days),
            }
        )
    return out
