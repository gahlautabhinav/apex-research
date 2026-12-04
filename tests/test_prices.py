import numpy as np
import pandas as pd
import pytest

from apexlab.data.prices import load_prices

IDX = pd.date_range("2024-01-01", periods=3, freq="B")


def fake_downloader(seen):
    def dl(tickers, start, end):
        seen.append(list(tickers))
        return pd.DataFrame({t: [1.0, 2.0, 3.0] for t in tickers}, index=IDX)
    return dl


def test_suffix_added_and_stripped(tmp_path):
    seen = []
    out = load_prices(["RELIANCE", "TCS"], "2024-01-01", "2024-01-05",
                      downloader=fake_downloader(seen), cache_dir=tmp_path)
    assert sorted(seen[0]) == ["RELIANCE.NS", "TCS.NS"]
    assert list(out.columns) == ["RELIANCE", "TCS"]
    assert isinstance(out.index, pd.DatetimeIndex)


def test_existing_suffix_kept(tmp_path):
    seen = []
    out = load_prices(["INFY.BO"], "2024-01-01", "2024-01-05",
                      downloader=fake_downloader(seen), cache_dir=tmp_path)
    assert seen[0] == ["INFY.BO"]
    assert list(out.columns) == ["INFY.BO"]


def test_failed_symbol_raises(tmp_path):
    def dl(tickers, start, end):
        return pd.DataFrame({"RELIANCE.NS": [1.0, 2.0, 3.0], "TCS.NS": [np.nan] * 3}, index=IDX)

    with pytest.raises(ValueError, match="TCS"):
        load_prices(["RELIANCE", "TCS"], "2024-01-01", "2024-01-05", downloader=dl, cache_dir=tmp_path)


def test_missing_column_raises(tmp_path):
    def dl(tickers, start, end):
        return pd.DataFrame({"RELIANCE.NS": [1.0, 2.0, 3.0]}, index=IDX)

    with pytest.raises(ValueError, match="TYPO"):
        load_prices(["RELIANCE", "TYPO"], "2024-01-01", "2024-01-05", downloader=dl, cache_dir=tmp_path)


def test_empty_symbols_raises(tmp_path):
    with pytest.raises(ValueError):
        load_prices([], "2024-01-01", "2024-01-05", downloader=fake_downloader([]), cache_dir=tmp_path)
