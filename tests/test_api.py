from __future__ import annotations

from datetime import date

import pandas as pd
from fastapi.testclient import TestClient

from quant_lab.analytics.performance import PerformanceAnalyzer
from quant_lab.core.engine import BacktestEngine
from quant_lab.data.providers.base import MarketDataProvider
from quant_lab.interfaces import api
from quant_lab.storage.repository import InMemoryResultRepository
from quant_lab.strategy.registry import StrategyRegistry
from quant_lab.strategy.ma_cross import MACrossStrategy


class FakeProvider(MarketDataProvider):
    def get_bars(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=30, freq="D"),
                "open": [10 + i * 0.1 for i in range(30)],
                "high": [10.2 + i * 0.1 for i in range(30)],
                "low": [9.9 + i * 0.1 for i in range(30)],
                "close": [10 + i * 0.1 for i in range(30)],
                "volume": [1000 + i for i in range(30)],
            }
        )


def test_api_run_and_get() -> None:
    repo = InMemoryResultRepository()
    api.engine = BacktestEngine(
        data_provider=FakeProvider(),
        analyzer=PerformanceAnalyzer(),
        result_repository=repo,
    )
    registry = StrategyRegistry()
    registry.register("ma_cross", lambda **kwargs: MACrossStrategy(**kwargs))
    api.registry = registry
    api.repository = repo

    client = TestClient(api.app)
    run_resp = client.post(
        "/api/v1/backtests",
        json={
            "strategy": "ma_cross",
            "symbol": "600000.SH",
            "start": "2024-01-01",
            "end": "2024-02-01",
            "initial_cash": 100000,
        },
    )
    assert run_resp.status_code == 200
    run_id = run_resp.json()["run_id"]

    get_resp = client.get(f"/api/v1/backtests/{run_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["run_id"] == run_id
