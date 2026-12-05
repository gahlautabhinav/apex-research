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
    if symbol.startswith("^") or symbol.endswith((".NS", ".BO")):  # ^ = index (e.g. ^NSEI)
        return symbol
    return f"{symbol}.NS"


def load_prices(
    symbols: list[str],
    start: str,
    end: str,
    *,
    downloader: Downloader | None = None,
    cache_dir: Path = Path("data/cache"),
    refresh: bool = False,
    allow_missing: bool = False,
) -> pd.DataFrame:
    """Adjusted close prices; columns are `symbols` exactly as passed, index is a DatetimeIndex.

    Raises ValueError if `symbols` is empty or any symbol came back missing or all-NaN
    (typo or delisted) -- never silently drops a symbol. With `allow_missing=True` (large
    universes) missing symbols are dropped and listed in `result.attrs["missing"]`.
    """
    if not symbols:
        raise ValueError("symbols must not be empty")
    dl = downloader or _yfinance_downloader
    tickers = [_ticker(s) for s in symbols]
    key = {"src": "yfinance", "tickers": sorted(tickers), "start": start, "end": end}

    def fetch_validated() -> pd.DataFrame:
        raw = dl(tickers, start, end)
        empty = lambda frame, t: t not in frame.columns or frame[t].isna().all()
        retry = [t for t in tickers if empty(raw, t)]
        if retry and allow_missing and len(retry) < len(tickers):  # big batches drop tickers transiently: retry once
            again = dl(retry, start, end)
            got = [t for t in retry if not empty(again, t)]
            if got:
                raw = raw.reindex(columns=tickers)
                raw[got] = again[got].reindex(raw.index)
        failed = [s for s, t in zip(symbols, tickers) if empty(raw, t)]
        if failed and (not allow_missing or len(failed) == len(symbols)):
            # raise before caching, so a transient failure is never cached
            raise ValueError(f"no price data for: {', '.join(failed)} (typo, delisted, or transient download failure?)")
        return raw.reindex(columns=tickers)

    raw = cached({**key, "allow_missing": allow_missing}, fetch_validated, cache_dir=cache_dir, refresh=refresh)
    out = raw[tickers].copy()
    out.columns = list(symbols)
    missing = [s for s in symbols if out[s].isna().all()]
    out = out.drop(columns=missing)
    out.attrs["missing"] = missing
    out.index = pd.DatetimeIndex(out.index)
    return out
