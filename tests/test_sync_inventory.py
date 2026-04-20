from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from quant_lab.interfaces import api
from quant_lab.services.bar_sync import BarSyncService
from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository, SyncBarDayModel


def test_sync_inventory_endpoint(monkeypatch, tmp_path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path}/inv.db"
    repo = SqlAlchemyResultRepository(db_url)
    api.repository = repo
    api.sync_service = BarSyncService(repo.engine)

    with Session(repo.engine) as session:
        for d in (date(2024, 1, 2), date(2024, 1, 3)):
            session.merge(
                SyncBarDayModel(
                    symbol="600000",
                    timeframe="1d",
                    trade_date=d,
                    open=10.0,
                    high=10.5,
                    low=9.8,
                    close=10.2,
                    volume=1000.0,
                )
            )
        session.commit()

    monkeypatch.setattr(
        "quant_lab.services.sync_inventory.list_trade_dates",
        lambda s, e: [s, e] if s != e else [s],
    )
    monkeypatch.setattr(
        "quant_lab.services.sync_inventory._code_to_name",
        {"600000": "浦发银行"},
    )

    client = TestClient(api.app)
    r = client.get("/api/v1/sync/inventory")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["symbol"] == "600000"
    assert items[0]["short_name"] == "浦发银行"
    assert items[0]["timeframe"] == "1d"
    assert items[0]["synced_days"] == 2
    assert items[0]["total_trade_days"] == 2
