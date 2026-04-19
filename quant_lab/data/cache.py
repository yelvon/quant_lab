from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd


class ParquetCache:
    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_key(self, symbol: str, timeframe: str, start: date, end: date) -> Path:
        safe_symbol = symbol.replace(".", "_")
        return self.cache_dir / f"{safe_symbol}_{timeframe}_{start}_{end}.parquet"

    def load(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame | None:
        key = self._cache_key(symbol, timeframe, start, end)
        if not key.exists():
            return None
        return pd.read_parquet(key)

    def save(
        self, symbol: str, timeframe: str, start: date, end: date, data: pd.DataFrame
    ) -> None:
        key = self._cache_key(symbol, timeframe, start, end)
        data.to_parquet(key, index=False)
