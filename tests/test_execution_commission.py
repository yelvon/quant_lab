from __future__ import annotations

from quant_lab.domain.models import Side
from quant_lab.execution.model import FixedBpsExecutionModel


def test_commission_min_and_stamp_on_sell_only() -> None:
    m = FixedBpsExecutionModel(
        commission_rate=0.0001,
        slippage_bps=0.0,
        stamp_duty_rate_sell=0.001,
        min_commission=5.0,
    )
    buy_fee = m.commission(10_000.0, Side.BUY)
    assert buy_fee == 5.0
    sell_fee = m.commission(10_000.0, Side.SELL)
    assert sell_fee == 5.0 + 10.0
