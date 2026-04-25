"""T+1：同一根 bar 内先买后卖时，卖出量应被当日买入锁定裁剪。"""

from __future__ import annotations

from datetime import date

import pandas as pd

from quant_lab.analytics.performance import PerformanceAnalyzer
from quant_lab.core.contracts import BacktestRequest
from quant_lab.core.engine import BacktestEngine
from quant_lab.data.providers.base import MarketDataProvider
from quant_lab.domain.models import Bar, Side, Signal
from quant_lab.storage.repository import InMemoryResultRepository
from quant_lab.strategy.base import Strategy, StrategyContext


class _ThreeBarProvider(MarketDataProvider):
    def get_bars(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "datetime": [
                    pd.Timestamp("2024-01-02"),
                    pd.Timestamp("2024-01-03"),
                    pd.Timestamp("2024-01-04"),
                ],
                "open": [10.0, 10.0, 10.0],
                "high": [10.1, 10.1, 10.1],
                "low": [9.9, 9.9, 9.9],
                "close": [10.0, 10.0, 10.0],
                "volume": [1000.0, 1000.0, 1000.0],
            }
        )


class _BuyThenSellSameBar(Strategy):
    name = "buy_sell_same"

    def on_bar(self, bar: Bar, ctx: StrategyContext) -> list[Signal]:
        if bar.timestamp.date() == date(2024, 1, 3):
            return [
                Signal(symbol=bar.symbol, side=Side.BUY, quantity=100.0, reason="b"),
                Signal(symbol=bar.symbol, side=Side.SELL, quantity=100.0, reason="s"),
            ]
        return []


def test_t1_same_bar_sell_blocked_after_buy() -> None:
    engine = BacktestEngine(
        data_provider=_ThreeBarProvider(),
        analyzer=PerformanceAnalyzer(),
        result_repository=InMemoryResultRepository(),
    )
    req = BacktestRequest(
        strategy_name="buy_sell_same",
        symbol="600000.SH",
        start=date(2024, 1, 1),
        end=date(2024, 2, 1),
        initial_cash=50_000.0,
        position_ratio=1.0,
        short_window=2,
        long_window=3,
        t1_rules=True,
    )
    result = engine.run(req, _BuyThenSellSameBar())
    buys = [t for t in result.trades if t.side == Side.BUY]
    sells = [t for t in result.trades if t.side == Side.SELL]
    assert len(buys) == 1
    assert len(sells) == 0


def test_t1_disabled_allows_same_bar_roundtrip() -> None:
    engine = BacktestEngine(
        data_provider=_ThreeBarProvider(),
        analyzer=PerformanceAnalyzer(),
        result_repository=InMemoryResultRepository(),
    )
    req = BacktestRequest(
        strategy_name="buy_sell_same",
        symbol="600000.SH",
        start=date(2024, 1, 1),
        end=date(2024, 2, 1),
        initial_cash=50_000.0,
        position_ratio=1.0,
        short_window=2,
        long_window=3,
        t1_rules=False,
    )
    result = engine.run(req, _BuyThenSellSameBar())
    assert any(t.side == Side.SELL for t in result.trades)
