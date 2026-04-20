from __future__ import annotations

from datetime import date

import pandas as pd

from quant_lab.data.cache import ParquetCache
from quant_lab.data.providers.adata_provider import AdataProvider, normalize_adata_stock_code


def test_normalize_adata_stock_code() -> None:
    assert normalize_adata_stock_code("600000.SH") == "600000"
    assert normalize_adata_stock_code("000001.SZ") == "000001"
    assert normalize_adata_stock_code("600000") == "600000"
    assert normalize_adata_stock_code(" 688001.BJ ") == "688001"


def test_adata_provider_normalize_and_validate(tmp_path) -> None:
    def fake_fetcher(symbol: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "date": ["2024-01-01", "2024-01-02"],
                "open_price": [10.0, 10.5],
                "high_price": [10.6, 10.8],
                "low_price": [9.9, 10.2],
                "close_price": [10.4, 10.7],
                "vol": [1000, 1200],
            }
        )

    cache = ParquetCache(tmp_path)
    provider = AdataProvider(cache=cache, fetcher=fake_fetcher)
    df = provider.get_bars("600000.SH", "1d", date(2024, 1, 1), date(2024, 1, 5))

    assert list(df.columns) == ["datetime", "open", "high", "low", "close", "volume"]
    assert len(df) == 2


def test_adata_provider_reads_cache(tmp_path) -> None:
    calls = {"n": 0}

    def fake_fetcher(symbol: str, start: date, end: date) -> pd.DataFrame:
        calls["n"] += 1
        return pd.DataFrame(
            {
                "date": ["2024-01-01"],
                "open": [10.0],
                "high": [11.0],
                "low": [9.5],
                "close": [10.8],
                "volume": [1000],
            }
        )

    cache = ParquetCache(tmp_path)
    provider = AdataProvider(cache=cache, fetcher=fake_fetcher)
    provider.get_bars("600000.SH", "1d", date(2024, 1, 1), date(2024, 1, 5))
    provider.get_bars("600000.SH", "1d", date(2024, 1, 1), date(2024, 1, 5))
    assert calls["n"] == 1
