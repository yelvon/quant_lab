from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime

from quant_lab.domain.models import Side, Trade


@dataclass
class TradeStats:
    win_rate: float
    profit_factor: float
    avg_holding_days: float
    win_count: int
    lose_count: int


def compute_trade_stats(trades: list[Trade]) -> TradeStats:
    """FIFO 配对买卖，计算胜率、盈亏比、平均持仓天数（单标的）。"""
    if not trades:
        return TradeStats(0.0, 0.0, 0.0, 0, 0)

    sorted_trades = sorted(trades, key=lambda t: t.traded_at)
    pending: deque[tuple[float, float, datetime]] = deque()
    round_pnls: list[float] = []
    hold_days_list: list[float] = []

    for t in sorted_trades:
        if t.side == Side.BUY:
            pending.append((float(t.quantity), float(t.price), t.traded_at))
        else:
            sell_left = float(t.quantity)
            sell_price = float(t.price)
            sell_time = t.traded_at
            while sell_left > 1e-9 and pending:
                bqty, bprice, btime = pending[0]
                m = min(bqty, sell_left)
                gross = m * (sell_price - bprice)
                round_pnls.append(gross)
                days = (sell_time - btime).total_seconds() / 86400.0
                hold_days_list.append(days)

                nb = bqty - m
                if nb <= 1e-9:
                    pending.popleft()
                else:
                    pending[0] = (nb, bprice, btime)
                sell_left -= m

    if not round_pnls:
        return TradeStats(0.0, 0.0, 0.0, 0, 0)

    wins = [p for p in round_pnls if p > 0]
    losses = [p for p in round_pnls if p < 0]
    win_count = len(wins)
    lose_count = len(losses)
    win_rate = win_count / len(round_pnls) if round_pnls else 0.0

    sum_win = sum(wins) if wins else 0.0
    sum_loss_abs = abs(sum(losses)) if losses else 0.0
    if sum_loss_abs > 1e-12:
        profit_factor = sum_win / sum_loss_abs
    elif sum_win > 0:
        profit_factor = float("inf")
    else:
        profit_factor = 0.0
    if profit_factor == float("inf"):
        profit_factor = 999.99

    avg_hold = sum(hold_days_list) / len(hold_days_list) if hold_days_list else 0.0

    return TradeStats(
        win_rate=win_rate,
        profit_factor=profit_factor,
        avg_holding_days=avg_hold,
        win_count=win_count,
        lose_count=lose_count,
    )
