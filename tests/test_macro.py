import json
from pathlib import Path

import pandas as pd
import pytest

from apexlab.data.macro import fred, worldbank

FIX = Path(__file__).parent / "fixtures"


class Resp:
    def __init__(self, status_code=200, text="", payload=None):
        self.status_code, self.text, self._payload = status_code, text, payload

    def json(self):
        return self._payload


def get_returning(resp, seen=None):
    def get(url, **kw):
        if seen is not None:
            seen.append(url)
        return resp
    return get


def test_worldbank_wide_shape():
    payload = json.loads((FIX / "worldbank_gdp.json").read_text(encoding="utf-8"))
    seen = []
    df = worldbank("NY.GDP.MKTP.KD.ZG", ["IND", "CHN"], 2019, 2020, get=get_returning(Resp(payload=payload), seen))
    assert "country/IND;CHN/indicator/NY.GDP.MKTP.KD.ZG" in seen[0] and "date=2019:2020" in seen[0]
    assert sorted(df.columns) == ["CHN", "IND"]
    assert list(df.index) == [2019, 2020]
    assert df.loc[2020, "IND"] == pytest.approx(-5.78)
    assert pd.isna(df.loc[2019, "CHN"])


@pytest.mark.parametrize("header", ["observation_date", "DATE"])
def test_fred_both_date_headers(header):
    text = (FIX / "fred_sample.csv").read_text(encoding="utf-8").replace("observation_date", header)
    s = fred("DEXINUS", get=get_returning(Resp(text=text)))
    assert s.name == "DEXINUS"
    assert isinstance(s.index, pd.DatetimeIndex)
    assert s.iloc[0] == pytest.approx(83.21)


def test_fred_dot_is_nan():
    text = (FIX / "fred_sample.csv").read_text(encoding="utf-8")
    s = fred("DEXINUS", get=get_returning(Resp(text=text)))
    assert s.dtype == float
    assert pd.isna(s.iloc[1])


def test_http_error_raises():
    with pytest.raises(RuntimeError, match="500"):
        fred("DEXINUS", get=get_returning(Resp(status_code=500)))
    with pytest.raises(RuntimeError, match="500"):
        worldbank("X", ["IND"], 2019, 2020, get=get_returning(Resp(status_code=500)))
