"""Local parquet cache for fetched data. Raw data lives under data/ (gitignored)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable

import pandas as pd


def cached(
    key: dict,
    fetch: Callable[[], pd.DataFrame],
    *,
    cache_dir: Path = Path("data/cache"),
    refresh: bool = False,
) -> pd.DataFrame:
    """Return the frame for `key`, calling `fetch` only on a cache miss or when `refresh`."""
    digest = hashlib.sha256(json.dumps(key, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]
    path = Path(cache_dir) / f"{digest}.parquet"
    if path.exists() and not refresh:
        return pd.read_parquet(path)
    df = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)
    return df
