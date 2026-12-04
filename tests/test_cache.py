import pandas as pd

from apexlab.data.cache import cached


def test_second_call_uses_cache(tmp_path):
    calls = []

    def fetch():
        calls.append(1)
        return pd.DataFrame({"a": [1.0]})

    cached({"k": 1}, fetch, cache_dir=tmp_path)
    out = cached({"k": 1}, fetch, cache_dir=tmp_path)
    assert len(calls) == 1
    assert out["a"].iloc[0] == 1.0


def test_refresh_refetches(tmp_path):
    calls = []

    def fetch():
        calls.append(1)
        return pd.DataFrame({"a": [float(len(calls))]})

    cached({"k": 1}, fetch, cache_dir=tmp_path)
    out = cached({"k": 1}, fetch, cache_dir=tmp_path, refresh=True)
    assert len(calls) == 2
    assert out["a"].iloc[0] == 2.0


def test_different_key_no_collision(tmp_path):
    cached({"s": "X", "end": "2024"}, lambda: pd.DataFrame({"v": [1.0]}), cache_dir=tmp_path)
    b = cached({"s": "X", "end": "2025"}, lambda: pd.DataFrame({"v": [2.0]}), cache_dir=tmp_path)
    assert b["v"].iloc[0] == 2.0
