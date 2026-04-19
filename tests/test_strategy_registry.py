from __future__ import annotations

import pytest

from quant_lab.strategy.ma_cross import MACrossStrategy
from quant_lab.strategy.registry import StrategyRegistry


def test_strategy_registry_register_and_create() -> None:
    registry = StrategyRegistry()
    registry.register("ma_cross", lambda **kwargs: MACrossStrategy(**kwargs))
    strategy = registry.create("ma_cross", short_window=3, long_window=5)
    assert isinstance(strategy, MACrossStrategy)
    assert strategy.short_window == 3


def test_strategy_registry_duplicate_name() -> None:
    registry = StrategyRegistry()
    registry.register("ma_cross", lambda **kwargs: MACrossStrategy(**kwargs))
    with pytest.raises(ValueError):
        registry.register("ma_cross", lambda **kwargs: MACrossStrategy(**kwargs))
