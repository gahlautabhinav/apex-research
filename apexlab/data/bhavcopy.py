"""NSE daily bhavcopy archives: every equity traded each day, delisted companies included.

Why: today's index lists only survivors. The bhavcopy is the survivorship-free record.
Returns use CLOSE / PREVCLOSE - 1: NSE adjusts PREVCLOSE on ex-dates for splits and
bonuses, so the return series is corporate-action adjusted (price only, no dividends).
Personal research use at a polite request rate; raw files are cached locally, never committed.
"""
from __future__ import annotations

import io
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (research script)"}
NEW_FORMAT_FROM = date(2024, 7, 8)
EQUITY_SERIES = ("EQ", "BE", "BZ")  # BE/BZ: trade-to-trade segments a stock can move into
COLS = ["symbol", "series", "isin", "close", "prevclose", "value"]
_OLD = {"SYMBOL": "symbol", "SERIES": "series", "ISIN": "isin", "CLOSE": "close", "PREVCLOSE": "prevclose", "TOTTRDVAL": "value"}
_NEW = {"TckrSymb": "symbol", "SctySrs": "series", "ISIN": "isin", "ClsPric": "close", "PrvsClsgPric": "prevclose", "TtlTrfVal": "value"}


def _old_url(d: date) -> str:
    mon = d.strftime("%b").upper()
    return f"https://nsearchives.nseindia.com/content/historical/EQUITIES/{d.year}/{mon}/cm{d.day:02d}{mon}{d.year}bhav.csv.zip"


def _new_url(d: date) -> str:
    return f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"


def bhavcopy_url(d: date) -> str:
    return _new_url(d) if d >= NEW_FORMAT_FROM else _old_url(d)


def parse_bhavcopy(text: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip() for c in df.columns]
    df = df.rename(columns=_NEW if "TckrSymb" in df.columns else _OLD)[COLS]
    for c in ("symbol", "series", "isin"):
        df[c] = df[c].astype(str).str.strip()
    return df


def bhavcopy_day(d: date, *, get=requests.get, cache_dir: Path = Path("data/cache"), pause: float = 0.0) -> pd.DataFrame | None:
    """One day's equity bhavcopy, or None if NSE has no file (holiday/weekend)."""
    folder = Path(cache_dir) / "bhavcopy"
    hit, miss = folder / f"{d:%Y%m%d}.parquet", folder / f"{d:%Y%m%d}.none"
    if hit.exists():
        return pd.read_parquet(hit)
    if miss.exists():
        return None
    primary, other = (_new_url, _old_url) if d >= NEW_FORMAT_FROM else (_old_url, _new_url)
    for url_of in (primary, other):
        time.sleep(pause)
        resp = get(url_of(d), headers=HEADERS, timeout=60)
        if resp.status_code == 200:
            z = zipfile.ZipFile(io.BytesIO(resp.content))
            df = parse_bhavcopy(z.read(z.namelist()[0]).decode("utf-8", errors="replace"))
            folder.mkdir(parents=True, exist_ok=True)
            df.to_parquet(hit)
            return df
        if resp.status_code != 404:  # transient: raise, never cache
            raise RuntimeError(f"bhavcopy {d} request failed with HTTP {resp.status_code}")
    if d < date.today() - timedelta(days=3):  # recent days may not be published yet
        folder.mkdir(parents=True, exist_ok=True)
        miss.touch()
    return None


def load_bhavcopy(start, end, *, get=requests.get, cache_dir: Path = Path("data/cache"), pause: float = 0.3, progress=None) -> pd.DataFrame:
    """Long frame (date + COLS) for every calendar day in [start, end]; weekends included for muhurat sessions."""
    frames = []
    for d in pd.date_range(start, end, freq="D").date:
        df = bhavcopy_day(d, get=get, cache_dir=cache_dir, pause=pause)
        if df is not None:
            frames.append(df.assign(date=pd.Timestamp(d)))
        if progress:
            progress(d)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["date", *COLS])


def returns_panel(long: pd.DataFrame, series=EQUITY_SERIES) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Wide daily returns and traded value (INR), one column per security.

    A security is a chain of rows linked by symbol or ISIN, so a rename (same ISIN) or a
    face-value split (new ISIN, same symbol) stays one column, labelled by its latest symbol.
    """
    df = long[long["series"].isin(series)].copy()
    parent: dict[str, str] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for s, i in set(zip(df["symbol"], df["isin"])):
        parent[find("S:" + s)] = find("I:" + i)
    df["root"] = ["S:" + s for s in df["symbol"]]
    df["root"] = df["root"].map(find)
    df = df.sort_values(["date", "value"]).drop_duplicates(["root", "date"], keep="last")
    label = df.groupby("root")["symbol"].last()  # rows are date-sorted: last = latest symbol
    df["sec"] = df["root"].map(label)
    df["ret"] = df["close"] / df["prevclose"] - 1
    ret = df.pivot(index="date", columns="sec", values="ret").sort_index()
    val = df.pivot(index="date", columns="sec", values="value").reindex_like(ret)
    ret.columns.name = val.columns.name = None
    return ret, val
