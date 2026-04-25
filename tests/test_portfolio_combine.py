from __future__ import annotations

from quant_lab.research.portfolio import combine_weighted_equity_curves


def test_combine_weighted_equity_requires_overlap() -> None:
    a = [("2024-01-01T00:00:00", 100.0), ("2024-01-02T00:00:00", 101.0)]
    b = [("2024-01-01T00:00:00", 200.0), ("2024-01-02T00:00:00", 198.0)]
    out = combine_weighted_equity_curves([(0.5, a), (0.5, b)])
    assert len(out) == 2
    assert out[0][1] == 150.0
    assert out[1][1] == 149.5
