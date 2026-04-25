from __future__ import annotations

from dataclasses import dataclass

from quant_lab.domain.models import Bar, Side, Signal
from quant_lab.strategy.base import Strategy, StrategyContext


@dataclass
class MACrossStrategy(Strategy):
    short_window: int = 5
    long_window: int = 20
    order_size: float = 100.0
    name: str = "ma_cross"

    def on_bar(self, bar: Bar, ctx: StrategyContext) -> list[Signal]:
        if len(ctx.close_history) < self.long_window:
            return []

        short_ma = sum(ctx.close_history[-self.short_window :]) / self.short_window
        long_ma = sum(ctx.close_history[-self.long_window :]) / self.long_window

        signals: list[Signal] = []
        if short_ma > long_ma and not ctx.has_position:
            signals.append(
                Signal(
                    symbol=bar.symbol,
                    side=Side.BUY,
                    quantity=self.order_size,
                    reason="short_ma_above_long_ma",
                )
            )
        elif short_ma < long_ma and ctx.has_position:
            lot = 100.0
            cap = ctx.sellable_quantity
            if cap < lot:
                return signals
            raw = min(self.order_size, cap)
            sell_qty = int(raw / lot) * lot
            if sell_qty <= 0:
                return signals
            signals.append(
                Signal(
                    symbol=bar.symbol,
                    side=Side.SELL,
                    quantity=float(sell_qty),
                    reason="short_ma_below_long_ma",
                )
            )
        return signals
