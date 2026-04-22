from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from quant_lab.core.contracts import BacktestResult
from quant_lab.domain.models import Side, Trade
from quant_lab.storage.repository import ResultRepository


class Base(DeclarativeBase):
    pass


class BacktestRunModel(Base):
    __tablename__ = "backtest_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    total_return: Mapped[float] = mapped_column(Float)
    annual_return: Mapped[float] = mapped_column(Float)
    max_drawdown: Mapped[float] = mapped_column(Float)
    sharpe: Mapped[float] = mapped_column(Float)
    equity_curve_json: Mapped[str] = mapped_column(Text)
    trades_json: Mapped[str] = mapped_column(Text)
    report_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SyncBarDayModel(Base):
    """按交易日落库的行情；回测引擎只读此表，不直接请求 adata。"""

    __tablename__ = "sync_bar_days"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    timeframe: Mapped[str] = mapped_column(String(8), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0.0)


class SyncDayStatusModel(Base):
    __tablename__ = "sync_day_status"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    timeframe: Mapped[str] = mapped_column(String(8), primary_key=True)
    trade_date: Mapped[date] = mapped_column(Date, primary_key=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SqlAlchemyResultRepository(ResultRepository):
    def __init__(self, database_url: str) -> None:
        self.engine = create_engine(
            database_url,
            future=True,
            pool_pre_ping=True,
        )
        Base.metadata.create_all(self.engine)

    def save(self, result: BacktestResult) -> None:
        import json

        equity_curve_json = json.dumps(result.equity_curve, ensure_ascii=False)
        trades_json = json.dumps(
            [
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
            ensure_ascii=False,
        )
        report_payload = {
            "win_rate": result.win_rate,
            "profit_factor": result.profit_factor,
            "avg_holding_days": result.avg_holding_days,
            "win_count": result.win_count,
            "lose_count": result.lose_count,
            "drawdown_curve": result.drawdown_curve,
            "monthly_returns": result.monthly_returns,
        }
        report_json = json.dumps(report_payload, ensure_ascii=False)
        row = BacktestRunModel(
            run_id=result.run_id,
            symbol=result.symbol,
            total_return=result.total_return,
            annual_return=result.annual_return,
            max_drawdown=result.max_drawdown,
            sharpe=result.sharpe,
            equity_curve_json=equity_curve_json,
            trades_json=trades_json,
            report_json=report_json,
        )
        with Session(self.engine) as session:
            session.merge(row)
            session.commit()

    def get(self, run_id: str) -> BacktestResult | None:
        import json

        with Session(self.engine) as session:
            row = session.execute(
                select(BacktestRunModel).where(BacktestRunModel.run_id == run_id)
            ).scalar_one_or_none()
        if row is None:
            return None

        equity_curve = json.loads(row.equity_curve_json)
        trade_dicts = json.loads(row.trades_json)
        trades = [
            Trade(
                symbol=t["symbol"],
                side=Side(t["side"]),
                quantity=float(t["quantity"]),
                price=float(t["price"]),
                commission=float(t["commission"]),
                traded_at=datetime.fromisoformat(t["traded_at"]),
            )
            for t in trade_dicts
        ]
        extra = (
            json.loads(row.report_json)
            if getattr(row, "report_json", None)
            else {}
        )
        return BacktestResult(
            run_id=row.run_id,
            symbol=row.symbol,
            total_return=row.total_return,
            annual_return=row.annual_return,
            max_drawdown=row.max_drawdown,
            sharpe=row.sharpe,
            equity_curve=equity_curve,
            trades=trades,
            win_rate=float(extra.get("win_rate", 0.0)),
            profit_factor=float(extra.get("profit_factor", 0.0)),
            avg_holding_days=float(extra.get("avg_holding_days", 0.0)),
            win_count=int(extra.get("win_count", 0)),
            lose_count=int(extra.get("lose_count", 0)),
            drawdown_curve=list(
                tuple(x) for x in extra.get("drawdown_curve", [])
            ),
            monthly_returns=list(
                tuple(x) for x in extra.get("monthly_returns", [])
            ),
        )
