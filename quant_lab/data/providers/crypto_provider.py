from __future__ import annotations

from datetime import date

import pandas as pd

from quant_lab.data.providers.base import MarketDataProvider


class CryptoProvider(MarketDataProvider):
    """二期扩展预留：币圈交易所数据接入适配器。"""

    def supports_market(self, market: str) -> bool:
        return market.lower() == "crypto"

    def get_bars(self, symbol: str, timeframe: str, start: date, end: date) -> pd.DataFrame:
        raise NotImplementedError("CryptoProvider 在 MVP 阶段未实现")
