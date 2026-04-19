from __future__ import annotations

from datetime import date

import pandas as pd
from typer.testing import CliRunner

from quant_lab.analytics.performance import PerformanceAnalyzer
from quant_lab.core.engine import BacktestEngine
from quant_lab.data.providers.base import MarketDataProvider
from quant_lab.interfaces import cli
from quant_lab.storage.repository import InMemoryResultRepository
from quant_lab.strategy.ma_cross import MACrossStrategy
from quant_lab.strategy.registry import StrategyRegistry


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


def test_cli_run(monkeypatch) -> None:
    engine = BacktestEngine(
        data_provider=FakeProvider(),
        analyzer=PerformanceAnalyzer(),
        result_repository=InMemoryResultRepository(),
    )
    registry = StrategyRegistry()
    registry.register("ma_cross", lambda **kwargs: MACrossStrategy(**kwargs))

    monkeypatch.setattr(cli, "build_engine", lambda: engine)
    monkeypatch.setattr(cli, "build_strategy_registry", lambda: registry)

    runner = CliRunner()
    result = runner.invoke(
        cli.cli,
        [
            "run",
            "--symbol",
            "600000.SH",
            "--start",
            "2024-01-01",
            "--end",
            "2024-02-01",
        ],
    )
    assert result.exit_code == 0
    assert "run_id=bt_" in result.stdout
