from __future__ import annotations

from abc import ABC, abstractmethod

from quant_lab.domain.models import PortfolioState, Signal


class RiskRule(ABC):
    @abstractmethod
    def check(self, signal: Signal, portfolio: PortfolioState, price: float) -> bool:
        raise NotImplementedError


class MaxPositionValueRule(RiskRule):
    def __init__(self, max_ratio: float = 0.3) -> None:
        self.max_ratio = max_ratio

    def check(self, signal: Signal, portfolio: PortfolioState, price: float) -> bool:
        equity = portfolio.cash + sum(pos.quantity * pos.avg_price for pos in portfolio.positions.values())
        if equity <= 0:
            return False
        order_value = signal.quantity * price
        return order_value / equity <= self.max_ratio


class RiskEngine:
    def __init__(self, rules: list[RiskRule] | None = None) -> None:
        self.rules = rules or []

    def allow(self, signal: Signal, portfolio: PortfolioState, price: float) -> bool:
        return all(rule.check(signal, portfolio, price) for rule in self.rules)
