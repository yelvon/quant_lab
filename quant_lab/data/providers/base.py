from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd


class MarketDataProvider(ABC):
    @abstractmethod
    def get_bars(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame:
        """Return OHLCV bars in a normalized DataFrame."""

    def supports_market(self, market: str) -> bool:
        return market.lower() == "a_share"
