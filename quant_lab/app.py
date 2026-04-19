from __future__ import annotations

from quant_lab.analytics.performance import PerformanceAnalyzer
from quant_lab.config import settings
from quant_lab.core.engine import BacktestEngine
from quant_lab.data.cache import ParquetCache
from quant_lab.data.providers.adata_provider import AdataProvider
from quant_lab.storage.sqlalchemy_repo import SqlAlchemyResultRepository
from quant_lab.strategy.ma_cross import MACrossStrategy
from quant_lab.strategy.registry import StrategyRegistry


def build_strategy_registry() -> StrategyRegistry:
    registry = StrategyRegistry()
    registry.register("ma_cross", lambda **kwargs: MACrossStrategy(**kwargs))
    return registry


def build_engine() -> BacktestEngine:
    cache = ParquetCache(settings.cache_dir)
    provider = AdataProvider(cache=cache)
    analyzer = PerformanceAnalyzer()
    repository = SqlAlchemyResultRepository(database_url=settings.database_url)
    return BacktestEngine(provider, analyzer, repository)
