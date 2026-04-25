from __future__ import annotations

from abc import ABC, abstractmethod

from quant_lab.domain.models import Side


class ExecutionModel(ABC):
    @abstractmethod
    def execution_price(self, close_price: float, side: Side) -> float:
        raise NotImplementedError

    @abstractmethod
    def commission(self, trade_notional: float, side: Side) -> float:
        raise NotImplementedError


class FixedBpsExecutionModel(ExecutionModel):
    """手续费（双边比例 + 可选单笔下限）+ 卖出单边印花税（可选）。"""

    def __init__(
        self,
        commission_rate: float,
        slippage_bps: float,
        *,
        stamp_duty_rate_sell: float = 0.0,
        min_commission: float = 0.0,
    ) -> None:
        self.commission_rate = commission_rate
        self.slippage_bps = slippage_bps
        self.stamp_duty_rate_sell = stamp_duty_rate_sell
        self.min_commission = min_commission

    def execution_price(self, close_price: float, side: Side) -> float:
        slip = close_price * (self.slippage_bps / 10_000)
        return close_price + slip if side == Side.BUY else close_price - slip

    def commission(self, trade_notional: float, side: Side) -> float:
        notional = abs(trade_notional)
        fee = notional * self.commission_rate
        if self.min_commission > 0:
            fee = max(fee, self.min_commission)
        if side == Side.SELL and self.stamp_duty_rate_sell > 0:
            fee += notional * self.stamp_duty_rate_sell
        return fee
