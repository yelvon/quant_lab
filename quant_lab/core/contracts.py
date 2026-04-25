from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from quant_lab.domain.models import Trade


@dataclass
class BacktestRequest:
    strategy_name: str
    symbol: str
    start: date
    end: date
    timeframe: str = "1d"
    initial_cash: float = 1_000_000.0
    commission_rate: float = 0.0003
    slippage_bps: float = 5.0
    stamp_duty_rate_sell: float = 0.0
    min_commission: float = 0.0
    t1_rules: bool = True
    position_ratio: float = 0.3
    short_window: int = 5
    long_window: int = 20
    stop_loss_pct: Optional[float] = None
    take_profit_pct: Optional[float] = None


@dataclass
class BacktestResult:
    run_id: str
    symbol: str
    total_return: float
    annual_return: float
    max_drawdown: float
    sharpe: float
    equity_curve: list[tuple[str, float]]
    trades: list[Trade]
    win_rate: float = 0.0
    profit_factor: float = 0.0
    avg_holding_days: float = 0.0
    win_count: int = 0
    lose_count: int = 0
    drawdown_curve: list[tuple[str, float]] = field(default_factory=list)
    monthly_returns: list[tuple[str, float]] = field(default_factory=list)
