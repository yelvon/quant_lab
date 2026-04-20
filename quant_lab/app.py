from __future__ import annotations

from quant_lab.analytics.performance import PerformanceAnalyzer
from quant_lab.config import settings
from quant_lab.core.engine import BacktestEngine
from quant_lab.data.providers.local_db_provider import LocalDbBarProvider
from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository
from quant_lab.strategy.ma_cross import MACrossStrategy
from quant_lab.strategy.registry import StrategyRegistry


def build_strategy_registry() -> StrategyRegistry:
    registry = StrategyRegistry()
    registry.register("ma_cross", lambda **kwargs: MACrossStrategy(**kwargs))
    return registry


def build_engine() -> BacktestEngine:
    """回测行情来自本地库 `sync_bar_days`（由同步接口拉取 adata 写入）；不直接请求 adata。"""
    repository = SqlAlchemyResultRepository(database_url=settings.database_url)
    provider = LocalDbBarProvider(repository.engine)
    analyzer = PerformanceAnalyzer()
    return BacktestEngine(provider, analyzer, repository)
