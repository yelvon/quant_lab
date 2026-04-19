from __future__ import annotations

from abc import ABC, abstractmethod

from quant_lab.domain.models import Side


class ExecutionModel(ABC):
    @abstractmethod
    def execution_price(self, close_price: float, side: Side) -> float:
        raise NotImplementedError

    @abstractmethod
    def commission(self, trade_notional: float) -> float:
        raise NotImplementedError


class FixedBpsExecutionModel(ExecutionModel):
    def __init__(self, commission_rate: float, slippage_bps: float) -> None:
        self.commission_rate = commission_rate
        self.slippage_bps = slippage_bps

    def execution_price(self, close_price: float, side: Side) -> float:
        slip = close_price * (self.slippage_bps / 10_000)
        return close_price + slip if side == Side.BUY else close_price - slip

    def commission(self, trade_notional: float) -> float:
        return abs(trade_notional) * self.commission_rate
