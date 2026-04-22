from __future__ import annotations

from abc import ABC, abstractmethod

from quant_lab.domain.models import PortfolioState, Signal, Side


class RiskRule(ABC):
    @abstractmethod
    def check(self, signal: Signal, portfolio: PortfolioState, price: float) -> bool:
        raise NotImplementedError


class MaxPositionValueRule(RiskRule):
    """限制开仓买单的名义金额不超过权益的一定比例；卖出平仓不受此规则拦截。"""

    def __init__(self, max_ratio: float = 0.3) -> None:
        self.max_ratio = max_ratio

    def check(self, signal: Signal, portfolio: PortfolioState, price: float) -> bool:
        if signal.side != Side.BUY:
            return True
        equity = portfolio.cash + sum(
            pos.quantity * pos.avg_price for pos in portfolio.positions.values()
        )
        if equity <= 0:
            return False
        order_value = signal.quantity * price
        # 浮点边界：名义略超时应视为拒绝；建仓单应事先在引擎侧按当日价裁剪手数
        return order_value <= equity * self.max_ratio + 1e-6


class RiskEngine:
    def __init__(self, rules: list[RiskRule] | None = None) -> None:
        self.rules = rules or []

    def allow(self, signal: Signal, portfolio: PortfolioState, price: float) -> bool:
        return all(rule.check(signal, portfolio, price) for rule in self.rules)
