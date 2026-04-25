from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterator, Literal, Optional, Tuple

import pandas as pd
from sqlalchemy import and_, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from quant_lab.config import settings
from quant_lab.data.providers.adata_provider import AdataProvider
from quant_lab.storage.sqlalchemy_repo import SyncBarDayModel, SyncDayStatusModel

logger = logging.getLogger(__name__)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | bar_sync | %(message)s",
            datefmt="%H:%M:%S",
        )
    )
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False

# 同一请求覆盖的日历跨度（交易日列表的首末日之差）。批量拉取可减少东财接口逐日空表/限流问题。
CHUNK_MAX_CALENDAR_DAYS = 90


def _split_trade_day_chunks(
    trade_days: list[date], max_calendar_days: int
) -> list[tuple[int, int]]:
    """将交易日索引切成多段，每段首尾日历差不超过 max_calendar_days。"""
    if not trade_days:
        return []
    out: list[tuple[int, int]] = []
    i = 0
    n = len(trade_days)
    while i < n:
        seg0 = trade_days[i]
        j = i
        while j + 1 < n and (trade_days[j + 1] - seg0).days <= max_calendar_days:
            j += 1
        out.append((i, j))
        i = j + 1
    return out


def list_trade_dates(start: date, end: date) -> list[date]:
    """使用 adata 深交所日历，汇总区间内交易日。"""
    try:
        from adata.stock.info import TradeCalendar
    except ImportError as exc:
        raise RuntimeError("需要安装 adata") from exc

    frames: list[pd.DataFrame] = []
    for year in range(start.year, end.year + 1):
        frames.append(TradeCalendar().trade_calendar(year=year))
    if not frames:
        return []
    cal = pd.concat(frames, ignore_index=True)
    cal["trade_date"] = pd.to_datetime(cal["trade_date"])
    mask = (
        (cal["trade_status"] == 1)
        & (cal["trade_date"].dt.date >= start)
        & (cal["trade_date"].dt.date <= end)
    )
    dates = sorted(cal.loc[mask, "trade_date"].dt.date.unique().tolist())
    return list(dates)


def _pick_day_row(df: pd.DataFrame, d: date) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    dt = pd.to_datetime(df["datetime"])
    sub = df.loc[dt.dt.date == d]
    return sub


def _validate_row(row: pd.Series) -> Tuple[bool, Optional[str]]:
    try:
        o, h, low, c, v = (
            float(row["open"]),
            float(row["high"]),
            float(row["low"]),
            float(row["close"]),
            float(row.get("volume", 0) or 0),
        )
    except (TypeError, ValueError, KeyError) as exc:
        return False, f"字段解析失败: {exc}"
    if low > h:
        return False, "low > high"
    if v < 0:
        return False, "volume < 0"
    if pd.isna(o) or pd.isna(h) or pd.isna(low) or pd.isna(c):
        return False, "存在 NaN"
    return True, None


@dataclass
class SyncSummary:
    processed: int
    skipped_complete: int
    succeeded: int
    failed: int


class BarSyncService:
    """按交易日同步行情；完整日跳过 adata 请求。"""

    def __init__(
        self,
        engine: Engine,
        *,
        bar_source: str | None = None,
        adj_type: str | None = None,
    ) -> None:
        self.engine = engine
        self._provider = AdataProvider(cache=None)
        self._bar_source = bar_source or settings.bar_source_label
        self._adj_type = adj_type or settings.bar_adj_type

    def _is_complete(
        self, session: Session, symbol: str, timeframe: str, d: date
    ) -> bool:
        st = session.execute(
            select(SyncDayStatusModel).where(
                and_(
                    SyncDayStatusModel.symbol == symbol,
                    SyncDayStatusModel.timeframe == timeframe,
                    SyncDayStatusModel.trade_date == d,
                    SyncDayStatusModel.status == "complete",
                )
            )
        ).scalar_one_or_none()
        bar = session.execute(
            select(SyncBarDayModel).where(
                and_(
                    SyncBarDayModel.symbol == symbol,
                    SyncBarDayModel.timeframe == timeframe,
                    SyncBarDayModel.trade_date == d,
                )
            )
        ).scalar_one_or_none()
        return st is not None and bar is not None

    def _persist_trading_day(
        self,
        session: Session,
        symbol: str,
        timeframe: str,
        d: date,
        day_df: pd.DataFrame,
    ) -> Literal["ok", "fail"]:
        """将已截取的单日 K 线写入库（day_df 为当日 0/1 行）。"""
        if day_df is None or day_df.empty:
            self._upsert_status(
                session,
                symbol,
                timeframe,
                d,
                "incomplete",
                "该交易日无 K 线行",
            )
            return "fail"

        if len(day_df) > 1:
            self._upsert_status(
                session,
                symbol,
                timeframe,
                d,
                "incomplete",
                f"期望 1 行，实际 {len(day_df)} 行",
            )
            return "fail"

        row = day_df.iloc[0]
        ok, err = _validate_row(row)
        if not ok:
            self._upsert_status(
                session, symbol, timeframe, d, "incomplete", err or "校验失败"
            )
            return "fail"

        o, h, low, c, v = (
            float(row["open"]),
            float(row["high"]),
            float(row["low"]),
            float(row["close"]),
            float(row.get("volume", 0) or 0),
        )
        session.merge(
            SyncBarDayModel(
                symbol=symbol,
                timeframe=timeframe,
                trade_date=d,
                open=o,
                high=h,
                low=low,
                close=c,
                volume=v,
                bar_source=self._bar_source,
                adj_type=self._adj_type,
            )
        )
        self._upsert_status(session, symbol, timeframe, d, "complete", None)
        return "ok"

    def _process_one_day(
        self,
        session: Session,
        symbol: str,
        timeframe: str,
        d: date,
    ) -> Literal["ok", "fail"]:
        try:
            raw = self._provider.get_bars(symbol, timeframe, d, d)
        except Exception as exc:
            self._upsert_status(
                session, symbol, timeframe, d, "failed", str(exc)[:2000]
            )
            return "fail"

        day_df = _pick_day_row(raw, d)
        return self._persist_trading_day(session, symbol, timeframe, d, day_df)

    @staticmethod
    def _upsert_status(
        session: Session,
        symbol: str,
        timeframe: str,
        d: date,
        status: str,
        error_message: str | None,
    ) -> None:
        session.merge(
            SyncDayStatusModel(
                symbol=symbol,
                timeframe=timeframe,
                trade_date=d,
                status=status,
                error_message=error_message,
                updated_at=datetime.utcnow(),
            )
        )

    def iter_sync_range(
        self,
        symbol: str,
        timeframe: str,
        start: date,
        end: date,
    ) -> Iterator[dict[str, Any]]:
        """逐日同步并产出 NDJSON 可用事件；服务端同时写 logging。"""
        if timeframe != "1d":
            raise ValueError("当前仅支持 1d")

        trade_days = list_trade_dates(start, end)
        total = len(trade_days)
        logger.info(
            "行情同步开始 symbol=%s timeframe=%s 交易日数=%d 区间=%s..%s",
            symbol,
            timeframe,
            total,
            start,
            end,
        )
        yield {
            "type": "start",
            "symbol": symbol,
            "timeframe": timeframe,
            "total": total,
            "start": start.isoformat(),
            "end": end.isoformat(),
        }

        processed = 0
        skipped = 0
        succeeded = 0
        failed = 0

        chunks = _split_trade_day_chunks(trade_days, CHUNK_MAX_CALENDAR_DAYS)
        logger.info(
            "行情同步分块拉取：共 %d 段（每段最多跨 %d 个自然日）",
            len(chunks),
            CHUNK_MAX_CALENDAR_DAYS,
        )

        with Session(self.engine) as session:
            for i0, i1 in chunks:
                cal_lo, cal_hi = trade_days[i0], trade_days[i1]
                chunk_df: pd.DataFrame | None = None
                chunk_err: str | None = None
                try:
                    chunk_df = self._provider.get_bars(
                        symbol, timeframe, cal_lo, cal_hi
                    )
                except Exception as exc:
                    chunk_err = str(exc)[:2000]
                    logger.warning(
                        "行情同步 chunk 拉取失败 %s..%s: %s",
                        cal_lo,
                        cal_hi,
                        chunk_err,
                    )

                for idx in range(i0, i1 + 1):
                    d = trade_days[idx]
                    pos = idx + 1
                    processed += 1
                    if self._is_complete(session, symbol, timeframe, d):
                        skipped += 1
                        logger.info(
                            "行情同步 [%d/%d] %s %s 跳过(已完整)",
                            pos,
                            total,
                            symbol,
                            d,
                        )
                        yield {
                            "type": "progress",
                            "current": pos,
                            "total": total,
                            "trade_date": d.isoformat(),
                            "result": "skipped_complete",
                        }
                        continue

                    if chunk_df is None:
                        self._upsert_status(
                            session,
                            symbol,
                            timeframe,
                            d,
                            "failed",
                            chunk_err or "chunk 行情拉取失败",
                        )
                        r = "fail"
                        failed += 1
                    else:
                        day_df = _pick_day_row(chunk_df, d)
                        r = self._persist_trading_day(
                            session, symbol, timeframe, d, day_df
                        )
                        if r == "ok":
                            succeeded += 1
                        else:
                            failed += 1

                    session.commit()
                    logger.info(
                        "行情同步 [%d/%d] %s %s -> %s",
                        pos,
                        total,
                        symbol,
                        d,
                        r,
                    )
                    yield {
                        "type": "progress",
                        "current": pos,
                        "total": total,
                        "trade_date": d.isoformat(),
                        "result": r,
                    }

        logger.info(
            "行情同步结束 symbol=%s 处理=%d 跳过=%d 成功=%d 失败=%d",
            symbol,
            processed,
            skipped,
            succeeded,
            failed,
        )
        yield {
            "type": "done",
            "symbol": symbol,
            "timeframe": timeframe,
            "processed": processed,
            "skipped_complete": skipped,
            "succeeded": succeeded,
            "failed": failed,
        }

    def sync_range(
        self,
        symbol: str,
        timeframe: str,
        start: date,
        end: date,
    ) -> SyncSummary:
        summary: SyncSummary | None = None
        for ev in self.iter_sync_range(symbol, timeframe, start, end):
            if ev.get("type") == "done":
                summary = SyncSummary(
                    processed=int(ev["processed"]),
                    skipped_complete=int(ev["skipped_complete"]),
                    succeeded=int(ev["succeeded"]),
                    failed=int(ev["failed"]),
                )
        if summary is None:
            raise RuntimeError("同步未产生结束事件")
        return summary

    def status_rows(
        self, symbol: str, timeframe: str, start: date, end: date
    ) -> list[dict[str, object]]:
        trade_days = list_trade_dates(start, end)
        with Session(self.engine) as session:
            st_rows = session.execute(
                select(SyncDayStatusModel).where(
                    and_(
                        SyncDayStatusModel.symbol == symbol,
                        SyncDayStatusModel.timeframe == timeframe,
                        SyncDayStatusModel.trade_date >= start,
                        SyncDayStatusModel.trade_date <= end,
                    )
                )
            ).scalars().all()
            by_date = {r.trade_date: r for r in st_rows}
            bar_rows = session.execute(
                select(SyncBarDayModel).where(
                    and_(
                        SyncBarDayModel.symbol == symbol,
                        SyncBarDayModel.timeframe == timeframe,
                        SyncBarDayModel.trade_date >= start,
                        SyncBarDayModel.trade_date <= end,
                    )
                )
            ).scalars().all()
            bar_dates = {b.trade_date for b in bar_rows}

        out: list[dict[str, object]] = []
        for d in trade_days:
            r = by_date.get(d)
            if r is not None:
                out.append(
                    {
                        "trade_date": r.trade_date.isoformat(),
                        "status": r.status,
                        "error_message": r.error_message,
                        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                    }
                )
            elif d in bar_dates:
                out.append(
                    {
                        "trade_date": d.isoformat(),
                        "status": "complete",
                        "error_message": None,
                        "updated_at": None,
                    }
                )
            else:
                out.append(
                    {
                        "trade_date": d.isoformat(),
                        "status": "pending",
                        "error_message": None,
                        "updated_at": None,
                    }
                )
        return out

    def clear_failed(
        self,
        symbol: str,
        timeframe: str,
        dates: list[date] | None,
        *,
        all_failed_in_range: bool,
        start: date | None,
        end: date | None,
    ) -> tuple[int, int]:
        """删除 failed/incomplete 的状态与行情，不删除 complete。"""
        deleted_status = 0
        deleted_bars = 0
        with Session(self.engine) as session:
            if all_failed_in_range and start is not None and end is not None:
                q = select(SyncDayStatusModel).where(
                    and_(
                        SyncDayStatusModel.symbol == symbol,
                        SyncDayStatusModel.timeframe == timeframe,
                        SyncDayStatusModel.trade_date >= start,
                        SyncDayStatusModel.trade_date <= end,
                        SyncDayStatusModel.status.in_(["failed", "incomplete"]),
                    )
                )
                rows = session.execute(q).scalars().all()
                dates = [r.trade_date for r in rows]
            if not dates:
                session.commit()
                return 0, 0

            for d in dates:
                st = session.execute(
                    select(SyncDayStatusModel).where(
                        and_(
                            SyncDayStatusModel.symbol == symbol,
                            SyncDayStatusModel.timeframe == timeframe,
                            SyncDayStatusModel.trade_date == d,
                        )
                    )
                ).scalar_one_or_none()
                if st is None or st.status not in ("failed", "incomplete"):
                    continue
                session.delete(st)
                deleted_status += 1
                bar = session.execute(
                    select(SyncBarDayModel).where(
                        and_(
                            SyncBarDayModel.symbol == symbol,
                            SyncBarDayModel.timeframe == timeframe,
                            SyncBarDayModel.trade_date == d,
                        )
                    )
                ).scalar_one_or_none()
                if bar:
                    session.delete(bar)
                    deleted_bars += 1
            session.commit()
        return deleted_status, deleted_bars

    def data_quality_report(
        self, symbol: str, timeframe: str, start: date, end: date
    ) -> dict[str, object]:
        """只读：覆盖度、缺日、失败状态日、OHLC 逻辑异常（low>high）与元数据分布。"""
        trade_days = list_trade_dates(start, end)
        n_expected = len(trade_days)
        expected_set = set(trade_days)
        with Session(self.engine) as session:
            bars = (
                session.execute(
                    select(SyncBarDayModel).where(
                        and_(
                            SyncBarDayModel.symbol == symbol,
                            SyncBarDayModel.timeframe == timeframe,
                            SyncBarDayModel.trade_date >= start,
                            SyncBarDayModel.trade_date <= end,
                        )
                    )
                )
                .scalars()
                .all()
            )
            failed_ct = session.execute(
                select(func.count()).select_from(SyncDayStatusModel).where(
                    and_(
                        SyncDayStatusModel.symbol == symbol,
                        SyncDayStatusModel.timeframe == timeframe,
                        SyncDayStatusModel.trade_date >= start,
                        SyncDayStatusModel.trade_date <= end,
                        SyncDayStatusModel.status == "failed",
                    )
                )
            ).scalar_one()
            incomplete_ct = session.execute(
                select(func.count()).select_from(SyncDayStatusModel).where(
                    and_(
                        SyncDayStatusModel.symbol == symbol,
                        SyncDayStatusModel.timeframe == timeframe,
                        SyncDayStatusModel.trade_date >= start,
                        SyncDayStatusModel.trade_date <= end,
                        SyncDayStatusModel.status == "incomplete",
                    )
                )
            ).scalar_one()

        by_date = {b.trade_date: b for b in bars}
        missing = sorted(expected_set - set(by_date.keys()))
        ohlc_violations = sum(1 for b in bars if b.low > b.high)
        extras = [d for d in by_date.keys() if d not in expected_set]
        bar_sources = sorted({str(b.bar_source) for b in bars if b.bar_source})
        adj_types = sorted({str(b.adj_type) for b in bars if b.adj_type})
        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "expected_trade_days": n_expected,
            "bars_in_range": len(bars),
            "missing_trade_dates": [d.isoformat() for d in missing[:50]],
            "missing_count": len(missing),
            "extra_calendar_days_count": len(extras),
            "sync_status_failed_count": int(failed_ct or 0),
            "sync_status_incomplete_count": int(incomplete_ct or 0),
            "ohlc_low_gt_high_count": ohlc_violations,
            "distinct_bar_sources": bar_sources,
            "distinct_adj_types": adj_types,
        }
