from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy.orm import Session

from quant_lab.data.providers.adata_provider import AdataProvider
from quant_lab.data.providers.local_db_provider import LocalDbBarProvider
from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository, SyncBarDayModel


def test_local_db_reads_synced_bars(monkeypatch, tmp_path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path}/t.db"
    repo = SqlAlchemyResultRepository(db_url)
    provider = LocalDbBarProvider(repo.engine)

    days = [date(2024, 1, 2), date(2024, 1, 3)]

    monkeypatch.setattr(
        "quant_lab.data.providers.local_db_provider.list_trade_dates",
        lambda s, e: days,
    )

    with Session(repo.engine) as session:
        for i, d in enumerate(days):
            session.merge(
                SyncBarDayModel(
                    symbol="600000.SH",
                    timeframe="1d",
                    trade_date=d,
                    open=10.0 + i,
                    high=10.5 + i,
                    low=9.5 + i,
                    close=10.2 + i,
                    volume=1000.0 + i,
                )
            )
        session.commit()

    df = provider.get_bars("600000.SH", "1d", days[0], days[-1])
    assert len(df) == 2
    assert list(df.columns) == list(AdataProvider.REQUIRED_COLUMNS)


def test_local_db_missing_days_raises(monkeypatch, tmp_path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path}/t.db"
    repo = SqlAlchemyResultRepository(db_url)
    provider = LocalDbBarProvider(repo.engine)

    days = [date(2024, 1, 2), date(2024, 1, 3)]
    monkeypatch.setattr(
        "quant_lab.data.providers.local_db_provider.list_trade_dates",
        lambda s, e: days,
    )

    with Session(repo.engine) as session:
        session.merge(
            SyncBarDayModel(
                symbol="600000.SH",
                timeframe="1d",
                trade_date=days[0],
                open=10.0,
                high=10.5,
                low=9.5,
                close=10.2,
                volume=1000.0,
            )
        )
        session.commit()

    with pytest.raises(ValueError, match="本地数据库缺少行情"):
        provider.get_bars("600000.SH", "1d", days[0], days[-1])
