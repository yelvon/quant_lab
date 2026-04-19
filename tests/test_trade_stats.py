from __future__ import annotations

from datetime import datetime

from quant_lab.analytics.trade_stats import compute_trade_stats
from quant_lab.domain.models import Side, Trade


def test_compute_trade_stats_round_trip() -> None:
    trades = [
        Trade("X", Side.BUY, 100, 10.0, 0.3, datetime(2024, 1, 1)),
        Trade("X", Side.SELL, 100, 11.0, 0.3, datetime(2024, 1, 5)),
    ]
    s = compute_trade_stats(trades)
    assert s.win_rate == 1.0
    assert s.win_count == 1
    assert s.lose_count == 0
    assert s.avg_holding_days > 0
