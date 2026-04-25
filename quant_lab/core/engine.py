from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from quant_lab.analytics.performance import PerformanceAnalyzer
from quant_lab.analytics.trade_stats import compute_trade_stats
from quant_lab.core.broker import SimBroker
from quant_lab.core.contracts import BacktestRequest, BacktestResult
from quant_lab.core.risk import MaxPositionValueRule, RiskEngine
from quant_lab.data.providers.base import MarketDataProvider
from quant_lab.domain.models import Bar, PortfolioState, Side, Signal
from quant_lab.execution.model import FixedBpsExecutionModel
from quant_lab.storage.repository import ResultRepository
from quant_lab.strategy.base import Strategy, StrategyContext


class BacktestEngine:
    def __init__(
        self,
        data_provider: MarketDataProvider,
        analyzer: PerformanceAnalyzer,
        result_repository: ResultRepository,
    ) -> None:
        self.data_provider = data_provider
        self.analyzer = analyzer
        self.result_repository = result_repository

    def run(self, request: BacktestRequest, strategy: Strategy) -> BacktestResult:
        bars_df = self.data_provider.get_bars(
            symbol=request.symbol,
            timeframe=request.timeframe,
            start=request.start,
            end=request.end,
        )
        bars = [
            Bar(
                symbol=request.symbol,
                timestamp=row.datetime.to_pydatetime()
                if hasattr(row.datetime, "to_pydatetime")
                else datetime.fromisoformat(str(row.datetime)),
                open=float(row.open),
                high=float(row.high),
                low=float(row.low),
                close=float(row.close),
                volume=float(row.volume),
            )
            for row in bars_df.itertuples(index=False)
        ]
        if not bars:
            raise ValueError("回测数据为空")

        execution_model = FixedBpsExecutionModel(
            commission_rate=request.commission_rate,
            slippage_bps=request.slippage_bps,
            stamp_duty_rate_sell=request.stamp_duty_rate_sell,
            min_commission=request.min_commission,
        )
        broker = SimBroker(execution_model)
        risk_engine = RiskEngine(
            rules=[MaxPositionValueRule(max_ratio=request.position_ratio)]
        )

        lot = 100.0
        first_close = max(bars[0].close, 1e-6)
        raw_shares = int(
            (request.initial_cash * request.position_ratio) / first_close / lot
        ) * lot
        order_size = max(lot, raw_shares) if raw_shares > 0 else lot
        if hasattr(strategy, "order_size"):
            setattr(strategy, "order_size", float(order_size))

        portfolio = PortfolioState(cash=request.initial_cash)
        closes: list[float] = []
        strategy.on_start()

        for bar in bars:
            closes.append(bar.close)
            session_buy_qty = 0.0
            position = portfolio.positions.get(request.symbol)
            pos_qty = float(position.quantity) if position and position.quantity > 0 else 0.0
            sellable = (
                max(0.0, pos_qty - session_buy_qty)
                if request.t1_rules
                else pos_qty
            )
            has_position = pos_qty > 0
            ctx = StrategyContext(
                symbol=request.symbol,
                now=bar.timestamp,
                close_history=closes,
                has_position=has_position,
                position_quantity=pos_qty,
                sellable_quantity=sellable,
            )
            signals = strategy.on_bar(bar, ctx)
            equity_now = portfolio.equity({request.symbol: bar.close})
            for signal in signals:
                if signal.side == Side.BUY:
                    max_notional = equity_now * request.position_ratio
                    max_qty = int(max_notional / bar.close / lot) * lot
                    if max_qty < lot:
                        continue
                    qty = min(signal.quantity, max_qty)
                    qty = int(qty / lot) * lot
                    if qty < lot:
                        continue
                    signal = Signal(
                        symbol=signal.symbol,
                        side=signal.side,
                        quantity=qty,
                        reason=signal.reason,
                    )
                elif signal.side == Side.SELL:
                    cap = max(0.0, pos_qty - session_buy_qty) if request.t1_rules else pos_qty
                    q = min(signal.quantity, cap)
                    q = int(q / lot) * lot
                    if q < lot:
                        continue
                    signal = Signal(
                        symbol=signal.symbol,
                        side=signal.side,
                        quantity=q,
                        reason=signal.reason,
                    )
                if not risk_engine.allow(signal, portfolio, bar.close):
                    continue
                trade = broker.execute(signal, bar)
                portfolio.cash = broker.apply_trade(portfolio.cash, portfolio.positions, trade)
                portfolio.trades.append(trade)
                if trade.side == Side.BUY:
                    session_buy_qty += float(trade.quantity)
                position = portfolio.positions.get(request.symbol)
                pos_qty = float(position.quantity) if position and position.quantity > 0 else 0.0

            position = portfolio.positions.get(request.symbol)
            pos_qty = float(position.quantity) if position and position.quantity > 0 else 0.0
            sellable_sl = (
                max(0.0, pos_qty - session_buy_qty) if request.t1_rules else pos_qty
            )
            if (
                pos_qty > 0
                and position
                and position.avg_price > 0
                and (request.stop_loss_pct is not None or request.take_profit_pct is not None)
            ):
                ret = (bar.close - position.avg_price) / position.avg_price
                exit_now = False
                if request.stop_loss_pct is not None and ret <= -request.stop_loss_pct:
                    exit_now = True
                if request.take_profit_pct is not None and ret >= request.take_profit_pct:
                    exit_now = True
                if exit_now:
                    q_sl = int(sellable_sl / lot) * lot
                    if q_sl < lot:
                        pass
                    else:
                        sig = Signal(
                            symbol=request.symbol,
                            side=Side.SELL,
                            quantity=float(q_sl),
                            reason="stop_loss_or_take_profit",
                        )
                        if risk_engine.allow(sig, portfolio, bar.close):
                            trade = broker.execute(sig, bar)
                            portfolio.cash = broker.apply_trade(
                                portfolio.cash, portfolio.positions, trade
                            )
                            portfolio.trades.append(trade)

            equity = portfolio.equity({request.symbol: bar.close})
            portfolio.history_equity.append((bar.timestamp, equity))

        strategy.on_finish()

        curve = [(dt.isoformat(), eq) for dt, eq in portfolio.history_equity]
        snapshot = self.analyzer.analyze(curve)
        dd_curve = self.analyzer.drawdown_curve(curve)
        monthly = self.analyzer.monthly_returns(curve)
        tstats = compute_trade_stats(portfolio.trades)

        result = BacktestResult(
            run_id=f"bt_{uuid4().hex[:12]}",
            symbol=request.symbol,
            total_return=snapshot.total_return,
            annual_return=snapshot.annual_return,
            max_drawdown=snapshot.max_drawdown,
            sharpe=snapshot.sharpe,
            equity_curve=curve,
            trades=portfolio.trades,
            win_rate=tstats.win_rate,
            profit_factor=tstats.profit_factor,
            avg_holding_days=tstats.avg_holding_days,
            win_count=tstats.win_count,
            lose_count=tstats.lose_count,
            drawdown_curve=dd_curve,
            monthly_returns=monthly,
        )
        self.result_repository.save(result)
        return result
