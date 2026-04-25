from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterator


@dataclass(frozen=True)
class WalkWindow:
    train_start: date
    train_end: date
    test_start: date
    test_end: date


def iter_walk_forward_windows(
    trade_dates: list[date],
    train_len: int,
    test_len: int,
) -> Iterator[WalkWindow]:
    """按「交易日个数」非重叠步进：每窗 train_len 个交易日训练、紧接 test_len 个交易日测试，再整体右移 test_len。

    调用方可对每窗分别跑回测或参数搜索；本函数不负责拉数或优化。
    """
    if train_len < 1 or test_len < 1:
        return
    dates = sorted(trade_dates)
    n = len(dates)
    if n < train_len + test_len:
        return
    i = 0
    while i + train_len + test_len <= n:
        tr = dates[i : i + train_len]
        te = dates[i + train_len : i + train_len + test_len]
        yield WalkWindow(tr[0], tr[-1], te[0], te[-1])
        i += test_len
