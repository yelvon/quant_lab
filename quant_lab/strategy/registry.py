from __future__ import annotations

from collections.abc import Callable

from quant_lab.strategy.base import Strategy


class StrategyRegistry:
    def __init__(self) -> None:
        self._builders: dict[str, Callable[..., Strategy]] = {}

    def register(self, name: str, builder: Callable[..., Strategy]) -> None:
        if name in self._builders:
            raise ValueError(f"策略 {name} 已注册")
        self._builders[name] = builder

    def create(self, name: str, **kwargs: object) -> Strategy:
        if name not in self._builders:
            available = ", ".join(sorted(self._builders.keys()))
            raise KeyError(f"未找到策略 {name}，可用策略: {available}")
        return self._builders[name](**kwargs)

    def names(self) -> list[str]:
        return sorted(self._builders.keys())
