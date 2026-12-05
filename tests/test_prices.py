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


def test_failed_download_not_cached(tmp_path):
    calls = []

    def flaky(tickers, start, end):
        calls.append(1)
        val = np.nan if len(calls) == 1 else 1.0  # first call: transient all-NaN
        return pd.DataFrame({"TCS.NS": [val] * 3}, index=IDX)

    with pytest.raises(ValueError):
        load_prices(["TCS"], "2024-01-01", "2024-01-05", downloader=flaky, cache_dir=tmp_path)
    out = load_prices(["TCS"], "2024-01-01", "2024-01-05", downloader=flaky, cache_dir=tmp_path)
    assert len(calls) == 2
    assert out["TCS"].iloc[0] == 1.0


def test_allow_missing_drops_and_records(tmp_path):
    def dl(tickers, start, end):
        return pd.DataFrame({"RELIANCE.NS": [1.0, 2.0, 3.0], "TCS.NS": [np.nan] * 3}, index=IDX)

    out = load_prices(["RELIANCE", "TCS"], "2024-01-01", "2024-01-05", downloader=dl,
                      cache_dir=tmp_path, allow_missing=True)
    assert list(out.columns) == ["RELIANCE"]
    assert out.attrs["missing"] == ["TCS"]


def test_index_symbol_not_suffixed(tmp_path):
    seen = []
    load_prices(["^NSEI"], "2024-01-01", "2024-01-05", downloader=fake_downloader(seen), cache_dir=tmp_path)
    assert seen[0] == ["^NSEI"]


def test_allow_missing_retries_failed_tickers_once(tmp_path):
    calls = []

    def dl(tickers, start, end):
        calls.append(list(tickers))
        if len(calls) == 1:  # transient: TCS empty on the first batch
            return pd.DataFrame({"RELIANCE.NS": [1.0, 2.0, 3.0], "TCS.NS": [np.nan] * 3}, index=IDX)
        return pd.DataFrame({"TCS.NS": [4.0, 5.0, 6.0]}, index=IDX)

    out = load_prices(["RELIANCE", "TCS"], "2024-01-01", "2024-01-05", downloader=dl, cache_dir=tmp_path, allow_missing=True)
    assert calls[1] == ["TCS.NS"]
    assert list(out.columns) == ["RELIANCE", "TCS"] and out.attrs["missing"] == []
