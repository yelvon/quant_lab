from __future__ import annotations

from datetime import date

from quant_lab.research.walk_forward import iter_walk_forward_windows


def test_walk_forward_non_overlapping() -> None:
    days = [date(2024, 1, i) for i in range(2, 20)]
    wins = list(iter_walk_forward_windows(days, train_len=5, test_len=2))
    assert len(wins) == 6
    assert wins[0].train_start == days[0]
    assert wins[0].test_end == days[6]
    assert wins[1].train_start == days[2]
