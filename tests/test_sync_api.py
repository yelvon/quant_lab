from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from quant_lab.interfaces import api
from quant_lab.services.bar_sync import BarSyncService


def test_sync_bars_stream_ndjson(monkeypatch, tmp_path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path}/stream.db"
    from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository

    repo = SqlAlchemyResultRepository(db_url)
    api.sync_service = BarSyncService(repo.engine)

    def fake_iter(self, symbol, timeframe, start, end):
        yield {
            "type": "start",
            "symbol": symbol,
            "timeframe": timeframe,
            "total": 0,
            "start": start.isoformat(),
            "end": end.isoformat(),
        }
        yield {
            "type": "done",
            "symbol": symbol,
            "timeframe": timeframe,
            "processed": 0,
            "skipped_complete": 0,
            "succeeded": 0,
            "failed": 0,
        }

    monkeypatch.setattr(BarSyncService, "iter_sync_range", fake_iter)

    client = TestClient(api.app)
    with client.stream(
        "POST",
        "/api/v1/sync/bars/stream",
        json={
            "symbol": "600000.SH",
            "timeframe": "1d",
            "start": "2024-01-01",
            "end": "2024-01-02",
        },
    ) as resp:
        assert resp.status_code == 200
        raw = b"".join(resp.iter_bytes()).decode()
    assert '"type"' in raw
    assert "done" in raw


def test_sync_status_empty_range(monkeypatch, tmp_path) -> None:
    db_url = f"sqlite+pysqlite:///{tmp_path}/t.db"
    from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository

    repo = SqlAlchemyResultRepository(db_url)
    api.sync_service = BarSyncService(repo.engine)

    def fake_trade_dates(start: date, end: date) -> list[date]:
        return []

    monkeypatch.setattr(
        "quant_lab.services.bar_sync.list_trade_dates", fake_trade_dates
    )

    client = TestClient(api.app)
    r = client.get(
        "/api/v1/sync/bars/status",
        params={
            "symbol": "600000.SH",
            "timeframe": "1d",
            "start": "2024-01-01",
            "end": "2024-01-05",
        },
    )
    assert r.status_code == 200
    assert r.json() == {"rows": []}
