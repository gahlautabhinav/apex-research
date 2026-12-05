"""NSE daily bhavcopy archives: every equity traded each day, delisted companies included.

Why: today's index lists only survivors. The bhavcopy is the survivorship-free record.
Returns use CLOSE / PREVCLOSE - 1 (price only, no dividends). PREVCLOSE is NOT adjusted for
splits or bonuses (checked: AXISBANK 2014-07-28 shows -80%), so run fix_corporate_actions on them.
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
    """Wide daily returns and traded value (INR), one column per company share (ISIN prefix INE).

    A security is a chain of rows linked by symbol or ISIN, so a rename (same ISIN) or a
    face-value split (new ISIN, same symbol) stays one column, labelled by its latest symbol.
    """
    # INE = company shares; INF = mutual funds/ETFs (GOLDBEES etc.), which are not stocks
    df = long[long["series"].isin(series) & long["isin"].str.startswith("INE")].copy()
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


# shares-after / shares-before for common Indian splits and bonuses (2:1 split = 2, bonus 1:1 = 2, bonus 1:2 = 1.5 ...)
ACTION_FACTORS = (1.5, 5 / 3, 2, 2.5, 3, 4, 5, 6, 10, 20)


def fix_corporate_actions(ret: pd.DataFrame, reference: pd.DataFrame | None = None, *, drop: float = -0.15, gap: float = 0.15,
                          snap_drop: float = -0.3, snap_tol: float = 0.03) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bhavcopy CLOSE/PREVCLOSE is NOT adjusted for splits/bonuses: an ex-date shows as a fake crash.

    1. reference: where bhavcopy drops more than `drop` and an adjusted source (e.g. yfinance auto_adjust)
       is at least `gap` higher that day, take the reference return. Only flagged days use it, so the
       reference's own errors elsewhere never enter.
    2. ratio: only where the reference has no data (e.g. delisted stocks): drops beyond `snap_drop` with
       1+r within `snap_tol` of 1/f for a common factor f are treated as that action: r becomes (1+r)*f - 1.
       Beyond -30% is outside NSE's 20% circuit band for non-F&O stocks, so a genuine move there is rare.
    Returns (fixed returns, log of every change: date, symbol, raw, fixed, method).
    """
    fixed = ret.copy()
    log = []
    ref = None
    if reference is not None:
        ref = reference.reindex(index=ret.index, columns=ret.columns)
        use = (ret < drop) & ref.notna() & (ref - ret > gap)
        for d, s in use.stack()[lambda x: x].index:
            log.append((d, s, ret.at[d, s], ref.at[d, s], "reference"))
        fixed = fixed.where(~use, ref)
    no_ref = ref.isna() if ref is not None else True
    remaining = fixed.where((fixed < snap_drop) & no_ref).stack()
    for (d, s), r in remaining.items():
        for f in ACTION_FACTORS:
            if abs((1 + r) * f - 1) < snap_tol:
                fixed.at[d, s] = (1 + r) * f - 1
                log.append((d, s, r, fixed.at[d, s], "ratio"))
                break
    return fixed, pd.DataFrame(log, columns=["date", "symbol", "raw", "fixed", "method"])
