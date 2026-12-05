"""Current Nifty index constituents from niftyindices.com (official CSVs).

These are TODAY's members only: using them for history introduces survivorship bias,
which every study using them must disclose.
"""
from __future__ import annotations

import io

import pandas as pd
import requests

BASE = "https://www.niftyindices.com/IndexConstituent/"
INDEX_FILES = {
    "nifty50": "ind_nifty50list.csv",
    "nifty100": "ind_nifty100list.csv",
    "nifty500": "ind_nifty500list.csv",
    "midcap150": "ind_niftymidcap150list.csv",
    "smallcap250": "ind_niftysmallcap250list.csv",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (research script)"}


def nifty_constituents(index: str, *, get=requests.get) -> pd.DataFrame:
    """Columns: symbol, company, industry."""
    if index not in INDEX_FILES:
        raise ValueError(f"unknown index {index!r}; choose from {sorted(INDEX_FILES)}")
    resp = get(BASE + INDEX_FILES[index], headers=HEADERS, timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"niftyindices request failed with HTTP {resp.status_code}")
    df = pd.read_csv(io.StringIO(resp.text))
    df.columns = [c.strip() for c in df.columns]
    return df.rename(columns={"Symbol": "symbol", "Company Name": "company", "Industry": "industry"})[
        ["symbol", "company", "industry"]
    ]
