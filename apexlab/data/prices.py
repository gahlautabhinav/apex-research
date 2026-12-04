"""NSE daily prices (adjusted close) via yfinance, cached locally."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import pandas as pd

from apexlab.data.cache import cached

Downloader = Callable[[list[str], str, str], pd.DataFrame]


def _yfinance_downloader(tickers: list[str], start: str, end: str) -> pd.DataFrame:
    import yfinance as yf

    df = yf.download(tickers, start=start, end=end, auto_adjust=True, progress=False)["Close"]
    if isinstance(df, pd.Series):  # single ticker
        df = df.to_frame(tickers[0])
    return df


def _ticker(symbol: str) -> str:
    return symbol if symbol.endswith((".NS", ".BO")) else f"{symbol}.NS"


def load_prices(
    symbols: list[str],
    start: str,
    end: str,
    *,
    downloader: Downloader | None = None,
    cache_dir: Path = Path("data/cache"),
    refresh: bool = False,
) -> pd.DataFrame:
    """Adjusted close prices; columns are `symbols` exactly as passed, index is a DatetimeIndex.

    Raises ValueError if `symbols` is empty or any symbol came back missing or all-NaN
    (typo or delisted) -- never silently drops a symbol.
    """
    if not symbols:
        raise ValueError("symbols must not be empty")
    dl = downloader or _yfinance_downloader
    tickers = [_ticker(s) for s in symbols]
    key = {"src": "yfinance", "tickers": sorted(tickers), "start": start, "end": end}

    def fetch_validated() -> pd.DataFrame:
        raw = dl(tickers, start, end)
        failed = [s for s, t in zip(symbols, tickers) if t not in raw.columns or raw[t].isna().all()]
        if failed:  # raise before caching, so a transient failure is never cached
            raise ValueError(f"no price data for: {', '.join(failed)} (typo, delisted, or transient download failure?)")
        return raw[tickers]

    raw = cached(key, fetch_validated, cache_dir=cache_dir, refresh=refresh)
    out = raw[tickers].copy()
    out.columns = list(symbols)
    out.index = pd.DatetimeIndex(out.index)
    return out
