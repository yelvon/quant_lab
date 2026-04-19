from __future__ import annotations

import math
from dataclasses import dataclass

import pandas as pd


@dataclass
class PerformanceSnapshot:
    total_return: float
    annual_return: float
    max_drawdown: float
    sharpe: float


class PerformanceAnalyzer:
    def drawdown_curve(self, equity_curve: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """与净值对齐的回撤序列 (datetime_iso, drawdown_ratio)。"""
        if len(equity_curve) < 2:
            return [(equity_curve[0][0], 0.0)] if equity_curve else []

        df = pd.DataFrame(equity_curve, columns=["datetime", "equity"])
        peak = df["equity"].cummax()
        dd = (df["equity"] / peak) - 1.0
        return [(str(df["datetime"].iloc[i]), float(dd.iloc[i])) for i in range(len(df))]

    def monthly_returns(self, equity_curve: list[tuple[str, float]]) -> list[tuple[str, float]]:
        """按自然月末收盘净值计算月度收益率 [(YYYY-MM, return), ...]。"""
        if len(equity_curve) < 2:
            return []

        df = pd.DataFrame(equity_curve, columns=["datetime", "equity"])
        df["dt"] = pd.to_datetime(df["datetime"])
        df = df.set_index("dt").sort_index()
        monthly = df["equity"].resample("ME").last()
        ret = monthly.pct_change().dropna()
        out: list[tuple[str, float]] = []
        for idx, val in ret.items():
            key = f"{idx.year}-{idx.month:02d}"
            out.append((key, float(val)))
        return out

    def analyze(self, equity_curve: list[tuple[str, float]]) -> PerformanceSnapshot:
        if len(equity_curve) < 2:
            return PerformanceSnapshot(0.0, 0.0, 0.0, 0.0)

        df = pd.DataFrame(equity_curve, columns=["datetime", "equity"])
        df["ret"] = df["equity"].pct_change().fillna(0.0)
        start = float(df["equity"].iloc[0])
        end = float(df["equity"].iloc[-1])
        total_return = (end / start) - 1.0 if start else 0.0

        periods = len(df)
        annual_factor = 252 / max(periods - 1, 1)
        annual_return = (1 + total_return) ** annual_factor - 1 if total_return > -1 else -1.0

        rolling_peak = df["equity"].cummax()
        drawdown = (df["equity"] / rolling_peak) - 1.0
        max_drawdown = float(drawdown.min())

        ret_std = float(df["ret"].std(ddof=0))
        sharpe = 0.0
        if ret_std > 0:
            sharpe = (float(df["ret"].mean()) / ret_std) * math.sqrt(252)

        return PerformanceSnapshot(
            total_return=total_return,
            annual_return=annual_return,
            max_drawdown=max_drawdown,
            sharpe=sharpe,
        )
