from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from quant_lab.services.bar_sync import BarSyncService
from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository, SyncBarDayModel


def test_data_quality_report(monkeypatch, tmp_path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path}/q.db"
    repo = SqlAlchemyResultRepository(db_url)
    svc = BarSyncService(repo.engine)

    days = [date(2024, 1, 2), date(2024, 1, 3)]
    monkeypatch.setattr(
        "quant_lab.services.bar_sync.list_trade_dates",
        lambda s, e: days,
    )

    with Session(repo.engine) as session:
        session.merge(
            SyncBarDayModel(
                symbol="600000.SH",
                timeframe="1d",
                trade_date=days[0],
                open=10.0,
                high=11.0,
                low=9.0,
                close=10.5,
                volume=1000.0,
                bar_source="test",
                adj_type="unknown",
            )
        )
        session.merge(
            SyncBarDayModel(
                symbol="600000.SH",
                timeframe="1d",
                trade_date=days[1],
                open=10.0,
                high=9.0,
                low=11.0,
                close=10.0,
                volume=1000.0,
                bar_source="test",
                adj_type="unknown",
            )
        )
        session.commit()

    rep = svc.data_quality_report("600000.SH", "1d", days[0], days[-1])
    assert rep["expected_trade_days"] == 2
    assert rep["bars_in_range"] == 2
    assert rep["missing_count"] == 0
    assert rep["ohlc_low_gt_high_count"] == 1
    assert "test" in rep["distinct_bar_sources"]
