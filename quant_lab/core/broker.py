from __future__ import annotations

from quant_lab.domain.models import Bar, Position, Signal, Side, Trade
from quant_lab.execution.model import ExecutionModel


class SimBroker:
    def __init__(self, execution_model: ExecutionModel) -> None:
        self.execution_model = execution_model

    def execute(self, signal: Signal, bar: Bar) -> Trade:
        exec_price = self.execution_model.execution_price(bar.close, signal.side)
        notional = exec_price * signal.quantity
        fee = self.execution_model.commission(notional, signal.side)
        return Trade(
            symbol=signal.symbol,
            side=signal.side,
            quantity=signal.quantity,
            price=exec_price,
            commission=fee,
            traded_at=bar.timestamp,
        )

    @staticmethod
    def apply_trade(portfolio_cash: float, positions: dict[str, Position], trade: Trade) -> float:
        pos = positions.get(trade.symbol, Position(symbol=trade.symbol))
        signed_qty = trade.quantity if trade.side == Side.BUY else -trade.quantity

        if trade.side == Side.BUY:
            new_qty = pos.quantity + trade.quantity
            if new_qty > 0:
                pos.avg_price = ((pos.avg_price * pos.quantity) + trade.price * trade.quantity) / new_qty
            pos.quantity = new_qty
            portfolio_cash -= (trade.price * trade.quantity) + trade.commission
        else:
            sell_qty = min(pos.quantity, trade.quantity)
            pos.quantity -= sell_qty
            portfolio_cash += (trade.price * sell_qty) - trade.commission
            if pos.quantity == 0:
                pos.avg_price = 0.0

        positions[trade.symbol] = pos
        return portfolio_cash
