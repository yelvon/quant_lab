from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class Bar:
    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


@dataclass
class Signal:
    symbol: str
    side: Side
    quantity: float
    reason: str = ""


@dataclass
class Order:
    symbol: str
    side: Side
    quantity: float
    created_at: datetime


@dataclass
class Trade:
    symbol: str
    side: Side
    quantity: float
    price: float
    commission: float
    traded_at: datetime


@dataclass
class Position:
    symbol: str
    quantity: float = 0.0
    avg_price: float = 0.0


@dataclass
class PortfolioState:
    cash: float
    positions: dict[str, Position] = field(default_factory=dict)
    history_equity: list[tuple[datetime, float]] = field(default_factory=list)
    trades: list[Trade] = field(default_factory=list)

    def market_value(self, latest_prices: dict[str, float]) -> float:
        return sum(
            pos.quantity * latest_prices.get(sym, 0.0)
            for sym, pos in self.positions.items()
        )

    def equity(self, latest_prices: dict[str, float]) -> float:
        return self.cash + self.market_value(latest_prices)
