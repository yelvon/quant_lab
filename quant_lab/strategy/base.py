from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from quant_lab.domain.models import Bar, Signal


@dataclass
class StrategyContext:
    symbol: str
    now: datetime
    close_history: list[float]
    has_position: bool
    position_quantity: float = 0.0
    #: T+1 下当日买入不可卖；未设置时策略应回退为 `position_quantity`
    sellable_quantity: float = 0.0


class Strategy(ABC):
    name: str = "base_strategy"

    def on_start(self) -> None:
        pass

    @abstractmethod
    def on_bar(self, bar: Bar, ctx: StrategyContext) -> list[Signal]:
        """Return trade signals for current bar."""

    def on_finish(self) -> None:
        pass
