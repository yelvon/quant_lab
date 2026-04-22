from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from quant_lab.data.providers.multi_source_daily import (
    DataFetchError,
    fetch_daily_bars_chain,
    parse_bar_source_chain,
)


def test_parse_bar_source_chain_default() -> None:
    assert parse_bar_source_chain("") == ["tushare", "akshare", "baostock", "adata"]
    assert parse_bar_source_chain(None) == ["tushare", "akshare", "baostock", "adata"]
    assert parse_bar_source_chain("ADATA, AKSHARE ") == ["adata", "akshare"]


def test_fetch_chain_prefers_first_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    import quant_lab.data.providers.multi_source_daily as msd

    def fake_akshare(symbol: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "trade_date": ["2024-01-02"],
                "open": [1.0],
                "high": [1.1],
                "low": [0.9],
                "close": [1.05],
                "volume": [100],
            }
        )

    monkeypatch.setattr(msd, "_fetch_akshare", fake_akshare)
    df, src = fetch_daily_bars_chain(
        "600000.SH",
        date(2024, 1, 1),
        date(2024, 1, 5),
        chain=["akshare", "baostock"],
    )
    assert src == "akshare"
    assert len(df) == 1


def test_fetch_chain_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    import quant_lab.data.providers.multi_source_daily as msd

    def fail_akshare(symbol: str, start: date, end: date) -> pd.DataFrame:
        raise ValueError("akshare down")

    def ok_baostock(symbol: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "trade_date": ["2024-01-03"],
                "open": [2.0],
                "high": [2.1],
                "low": [1.9],
                "close": [2.05],
                "volume": [200],
            }
        )

    monkeypatch.setattr(msd, "_fetch_akshare", fail_akshare)
    monkeypatch.setattr(msd, "_fetch_baostock", ok_baostock)
    df, src = fetch_daily_bars_chain(
        "000001.SZ",
        date(2024, 1, 1),
        date(2024, 1, 5),
        chain=["akshare", "baostock"],
    )
    assert src == "baostock"
    assert len(df) == 1


def test_tushare_skipped_without_token_falls_through(monkeypatch: pytest.MonkeyPatch) -> None:
    """链首为 tushare 且无 Token 时应跳过并尝试下一档。"""
    import quant_lab.data.providers.multi_source_daily as msd

    monkeypatch.setattr(msd.settings, "tushare_token", None)

    def fake_akshare(symbol: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "trade_date": ["2024-01-02"],
                "open": [1.0],
                "high": [1.1],
                "low": [0.9],
                "close": [1.05],
                "volume": [100],
            }
        )

    monkeypatch.setattr(msd, "_fetch_akshare", fake_akshare)
    df, src = fetch_daily_bars_chain(
        "600000.SH",
        date(2024, 1, 1),
        date(2024, 1, 5),
        chain=["tushare", "akshare"],
    )
    assert src == "akshare"
    assert len(df) == 1


def test_fetch_chain_tushare_first_when_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    import quant_lab.data.providers.multi_source_daily as msd

    monkeypatch.setattr(msd.settings, "tushare_token", "dummy_token")

    def fake_tushare(symbol: str, start: date, end: date) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "trade_date": ["20240102"],
                "open": [10.0],
                "high": [10.5],
                "low": [9.8],
                "close": [10.2],
                "volume": [5000.0],
            }
        )

    monkeypatch.setattr(msd, "_fetch_tushare", fake_tushare)

    def should_not_run(*args, **kwargs):
        raise AssertionError("akshare should not run when tushare succeeds")

    monkeypatch.setattr(msd, "_fetch_akshare", should_not_run)

    df, src = fetch_daily_bars_chain(
        "600000",
        date(2024, 1, 1),
        date(2024, 1, 5),
        chain=["tushare", "akshare"],
    )
    assert src == "tushare"
    assert len(df) == 1


def test_fetch_chain_all_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    import quant_lab.data.providers.multi_source_daily as msd

    def fail_ak(*args, **kwargs):
        raise ValueError("ak")

    def fail_bs(*args, **kwargs):
        raise ValueError("bs")

    monkeypatch.setattr(msd, "_fetch_akshare", fail_ak)
    monkeypatch.setattr(msd, "_fetch_baostock", fail_bs)

    with pytest.raises(DataFetchError):
        fetch_daily_bars_chain(
            "600000",
            date(2024, 1, 1),
            date(2024, 1, 5),
            chain=["akshare", "baostock"],
        )
