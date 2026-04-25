from __future__ import annotations

from typing import Iterable


def combine_weighted_equity_curves(
    weighted_curves: Iterable[tuple[float, list[tuple[str, float]]]],
) -> list[tuple[str, float]]:
    """将多条 `(权重, 净值曲线)` 按日期内键合并为组合净值（权重一般归一化和为 1）。

    仅合并各曲线均出现的日期；缺某日某标的则跳过该日（简单 MVP，避免外推填值）。
    """
    curves = list(weighted_curves)
    if not curves:
        return []
    weights = [float(w) for w, _ in curves]
    s = sum(weights)
    if s <= 0:
        raise ValueError("权重和须为正")
    wnorm = [w / s for w in weights]

    series_list = [c for _, c in curves]
    if not all(series_list):
        return []
    # 以第一条的时间轴为基准，要求其余在同键上有值
    base_keys = [t for t, _ in series_list[0]]
    out: list[tuple[str, float]] = []
    by_idx = [{t: eq for t, eq in s} for s in series_list]
    for t in base_keys:
        parts: list[float] = []
        ok = True
        for j, m in enumerate(by_idx):
            if t not in m:
                ok = False
                break
            parts.append(wnorm[j] * m[t])
        if ok:
            out.append((t, sum(parts)))
    return out
