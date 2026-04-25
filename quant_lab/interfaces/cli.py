from __future__ import annotations

from datetime import date

import typer

from quant_lab.net_env import ensure_eastmoney_no_proxy

ensure_eastmoney_no_proxy()

from quant_lab.app import build_engine, build_strategy_registry
from quant_lab.config import settings
from quant_lab.core.contracts import BacktestRequest

cli = typer.Typer(help="Quant Lab 回测命令行")


@cli.command("strategies")
def list_strategies() -> None:
    registry = build_strategy_registry()
    for name in registry.names():
        typer.echo(name)


@cli.command("run")
def run_backtest(
    symbol: str = typer.Option(..., help="标的代码，例如 600000.SH"),
    start: str = typer.Option(..., help="开始日期 YYYY-MM-DD"),
    end: str = typer.Option(..., help="结束日期 YYYY-MM-DD"),
    strategy: str = typer.Option("ma_cross", help="策略名"),
    initial_cash: float = typer.Option(settings.default_initial_cash, help="初始资金"),
    short_window: int = typer.Option(5, help="短均线周期"),
    long_window: int = typer.Option(20, help="长均线周期"),
    commission_rate: float = typer.Option(0.0003, help="手续费率"),
    slippage_bps: float = typer.Option(settings.default_slippage_bps, help="滑点(基点)"),
    stamp_duty_rate_sell: float = typer.Option(
        settings.default_stamp_duty_rate_sell, help="卖出印花税比例"
    ),
    min_commission: float = typer.Option(
        settings.default_min_commission, help="单笔佣金下限(元)"
    ),
    t1_rules: bool = typer.Option(settings.default_t1_rules, help="是否启用 T+1"),
    position_ratio: float = typer.Option(0.3, help="仓位比例上限"),
) -> None:
    engine = build_engine()
    registry = build_strategy_registry()
    strategy_obj = registry.create(
        strategy,
        short_window=short_window,
        long_window=long_window,
    )
    start_date = date.fromisoformat(start)
    end_date = date.fromisoformat(end)
    request = BacktestRequest(
        strategy_name=strategy,
        symbol=symbol,
        start=start_date,
        end=end_date,
        timeframe="1d",
        initial_cash=initial_cash,
        commission_rate=commission_rate,
        slippage_bps=slippage_bps,
        stamp_duty_rate_sell=stamp_duty_rate_sell,
        min_commission=min_commission,
        t1_rules=t1_rules,
        position_ratio=position_ratio,
        short_window=short_window,
        long_window=long_window,
    )
    result = engine.run(request, strategy_obj)
    typer.echo(
        f"run_id={result.run_id} symbol={result.symbol} "
        f"total_return={result.total_return:.4f} max_dd={result.max_drawdown:.4f} sharpe={result.sharpe:.4f}"
    )


if __name__ == "__main__":
    cli()
