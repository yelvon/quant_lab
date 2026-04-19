from __future__ import annotations

from quant_lab.analytics.performance import PerformanceAnalyzer


def test_performance_analyzer_metrics() -> None:
    curve = [
        ("2024-01-01T00:00:00", 100.0),
        ("2024-01-02T00:00:00", 102.0),
        ("2024-01-03T00:00:00", 101.0),
        ("2024-01-04T00:00:00", 105.0),
    ]
    perf = PerformanceAnalyzer().analyze(curve)
    assert perf.total_return > 0
    assert perf.max_drawdown <= 0
