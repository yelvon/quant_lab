from __future__ import annotations

from abc import ABC, abstractmethod

from quant_lab.core.contracts import BacktestResult


class ResultRepository(ABC):
    @abstractmethod
    def save(self, result: BacktestResult) -> None:
        raise NotImplementedError

    @abstractmethod
    def get(self, run_id: str) -> BacktestResult | None:
        raise NotImplementedError


class InMemoryResultRepository(ResultRepository):
    def __init__(self) -> None:
        self._store: dict[str, BacktestResult] = {}

    def save(self, result: BacktestResult) -> None:
        self._store[result.run_id] = result

    def get(self, run_id: str) -> BacktestResult | None:
        return self._store.get(run_id)
