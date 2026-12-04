"""Free macro sources with no API key: World Bank (India, China, ...) and FRED CSV."""
from __future__ import annotations

import io

import pandas as pd
import requests

WB_URL = "https://api.worldbank.org/v2/country/{countries}/indicator/{indicator}?format=json&per_page=20000&date={start}:{end}"
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"


def _ok(resp, what: str):
    if resp.status_code != 200:
        raise RuntimeError(f"{what} request failed with HTTP {resp.status_code}")
    return resp


def worldbank(indicator: str, countries: list[str], start: int, end: int, *, get=requests.get) -> pd.DataFrame:
    """Wide frame: integer year index (ascending), one column per ISO3 country code."""
    url = WB_URL.format(countries=";".join(countries), indicator=indicator, start=start, end=end)
    payload = _ok(get(url, timeout=30), "World Bank").json()
    rows = payload[1] if len(payload) > 1 and payload[1] else []
    long = pd.DataFrame(
        [(r["countryiso3code"], int(r["date"]), r["value"]) for r in rows],
        columns=["country", "year", "value"],
    )
    wide = long.pivot(index="year", columns="country", values="value").sort_index().astype(float)
    wide.columns.name = None
    return wide


def fred(series_id: str, *, get=requests.get) -> pd.Series:
    """FRED series as a float Series on a DatetimeIndex; FRED's '.' placeholder becomes NaN."""
    text = _ok(get(FRED_URL.format(series_id=series_id), timeout=30), "FRED").text
    df = pd.read_csv(io.StringIO(text), na_values=["."])
    date_col = "observation_date" if "observation_date" in df.columns else "DATE"
    s = pd.Series(df[series_id].astype(float).values, index=pd.DatetimeIndex(df[date_col]), name=series_id)
    return s
