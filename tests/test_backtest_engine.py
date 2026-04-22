from __future__ import annotations

from datetime import date

import pandas as pd

from quant_lab.analytics.performance import PerformanceAnalyzer
from quant_lab.core.contracts import BacktestRequest
from quant_lab.core.engine import BacktestEngine
from quant_lab.data.providers.base import MarketDataProvider
from quant_lab.storage.repository import InMemoryResultRepository
from quant_lab.strategy.ma_cross import MACrossStrategy


class FakeProvider(MarketDataProvider):
    def get_bars(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "datetime": pd.date_range("2024-01-01", periods=40, freq="D"),
                "open": [10 + i * 0.1 for i in range(40)],
                "high": [10.3 + i * 0.1 for i in range(40)],
                "low": [9.8 + i * 0.1 for i in range(40)],
                "close": [10 + i * 0.1 for i in range(40)],
                "volume": [1000 + i for i in range(40)],
            }
        )


def test_backtest_engine_runs() -> None:
    engine = BacktestEngine(
        data_provider=FakeProvider(),
        analyzer=PerformanceAnalyzer(),
        result_repository=InMemoryResultRepository(),
    )
    req = BacktestRequest(
        strategy_name="ma_cross",
        symbol="600000.SH",
        start=date(2024, 1, 1),
        end=date(2024, 2, 15),
        initial_cash=100_000,
        position_ratio=0.5,
        short_window=3,
        long_window=10,
    )
    result = engine.run(req, MACrossStrategy(short_window=3, long_window=10, order_size=100))
    assert result.run_id.startswith("bt_")
    assert result.symbol == "600000.SH"
    assert len(result.equity_curve) == 40
    assert len(result.drawdown_curve) == 40
    assert len(result.trades) >= 1, "均线交叉策略在趋势行情下应能产生成交（除非风控裁剪为 0）"
