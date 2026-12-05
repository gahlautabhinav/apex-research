import os
from pathlib import Path

import pytest

from apexlab.data.universe import INDEX_FILES, nifty_constituents

FIX = Path(__file__).parent / "fixtures"


class Resp:
    def __init__(self, status_code=200, text=""):
        self.status_code, self.text = status_code, text


def test_parses_symbols_and_industry():
    text = (FIX / "nifty_sample.csv").read_text(encoding="utf-8")
    seen = []
    df = nifty_constituents("nifty100", get=lambda url, **kw: seen.append(url) or Resp(text=text))
    assert seen[0].endswith(INDEX_FILES["nifty100"])
    assert list(df["symbol"]) == ["RELIANCE", "TCS"]
    assert list(df.columns) == ["symbol", "company", "industry"]


def test_unknown_index_raises():
    with pytest.raises(ValueError, match="nifty9999"):
        nifty_constituents("nifty9999")


def test_http_error_raises():
    with pytest.raises(RuntimeError, match="403"):
        nifty_constituents("nifty100", get=lambda url, **kw: Resp(status_code=403))


@pytest.mark.skipif(os.environ.get("APEX_LIVE") != "1", reason="set APEX_LIVE=1 for network tests")
def test_live_nifty500():
    df = nifty_constituents("nifty500")
    assert 490 <= len(df) <= 510
