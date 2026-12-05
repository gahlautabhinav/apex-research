import io
import os
import zipfile
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from apexlab.data.bhavcopy import bhavcopy_day, bhavcopy_url, load_bhavcopy, parse_bhavcopy, returns_panel

FIX = Path(__file__).parent / "fixtures"


class Resp:
    def __init__(self, status_code=200, content=b""):
        self.status_code, self.content = status_code, content


def zipped(name):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, (FIX / name).read_text(encoding="utf-8"))
    return buf.getvalue()


@pytest.mark.parametrize("name", ["bhav_old.csv", "bhav_new.csv"])
def test_parse_both_formats(name):
    df = parse_bhavcopy((FIX / name).read_text(encoding="utf-8"))
    assert list(df.columns) == ["symbol", "series", "isin", "close", "prevclose", "value"]
    rel = df.set_index("symbol").loc["RELIANCE"]
    assert rel["isin"] == "INE002A01018" and rel["series"] == "EQ"
    assert rel["close"] > 0 and rel["prevclose"] > 0 and rel["value"] > 1e8


def test_url_formats():
    assert bhavcopy_url(date(2014, 1, 2)).endswith("/2014/JAN/cm02JAN2014bhav.csv.zip")
    assert bhavcopy_url(date(2024, 7, 8)).endswith("BhavCopy_NSE_CM_0_0_0_20240708_F_0000.csv.zip")


def test_day_downloads_then_caches(tmp_path):
    calls = []
    get = lambda url, **kw: calls.append(url) or Resp(content=zipped("bhav_old.csv"))
    a = bhavcopy_day(date(2014, 1, 2), get=get, cache_dir=tmp_path)
    b = bhavcopy_day(date(2014, 1, 2), get=get, cache_dir=tmp_path)
    assert len(calls) == 1 and len(a) == len(b) == 2


def test_holiday_returns_none_and_is_cached(tmp_path):
    calls = []
    get = lambda url, **kw: calls.append(url) or Resp(status_code=404)
    assert bhavcopy_day(date(2014, 1, 26), get=get, cache_dir=tmp_path) is None
    assert bhavcopy_day(date(2014, 1, 26), get=get, cache_dir=tmp_path) is None
    assert len(calls) == 2  # primary + other-format fallback, once; then cached


def test_server_error_raises_not_cached(tmp_path):
    with pytest.raises(RuntimeError, match="503"):
        bhavcopy_day(date(2014, 1, 2), get=lambda url, **kw: Resp(status_code=503), cache_dir=tmp_path)
    assert not list(tmp_path.rglob("*"))  or not any(p.is_file() for p in tmp_path.rglob("*"))


def test_load_range_adds_date(tmp_path):
    get = lambda url, **kw: Resp(content=zipped("bhav_old.csv")) if "02JAN" in url else Resp(status_code=404)
    df = load_bhavcopy("2014-01-01", "2014-01-03", get=get, cache_dir=tmp_path, pause=0)
    assert set(df["date"]) == {pd.Timestamp("2014-01-02")}


def test_returns_panel_links_renames_and_isin_changes():
    rows = [  # OLD renamed to NEW (same ISIN); NEW later splits (new ISIN, same symbol)
        ("2020-01-01", "OLD", "EQ", "INE1", 100, 90, 5), ("2020-01-02", "NEW", "EQ", "INE1", 110, 100, 5),
        ("2020-01-03", "NEW", "EQ", "INE2", 60, 55, 5),  # post-split: prevclose adjusted
        ("2020-01-02", "BOND", "N1", "INE9", 1, 1, 5),   # non-equity series dropped
    ]
    long = pd.DataFrame(rows, columns=["date", "symbol", "series", "isin", "close", "prevclose", "value"])
    long["date"] = pd.to_datetime(long["date"])
    ret, val = returns_panel(long)
    assert list(ret.columns) == ["NEW"]
    assert ret["NEW"].round(4).tolist() == [round(100 / 90 - 1, 4), 0.1, round(60 / 55 - 1, 4)]
    assert val.shape == ret.shape


@pytest.mark.skipif(os.environ.get("APEX_LIVE") != "1", reason="set APEX_LIVE=1 for network tests")
def test_live_one_day(tmp_path):
    df = bhavcopy_day(date(2024, 7, 8), cache_dir=tmp_path)
    assert len(df) > 1000


def test_fix_corporate_actions_uses_reference_then_ratio_snap():
    from apexlab.data.bhavcopy import fix_corporate_actions
    idx = pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"])
    ret = pd.DataFrame({"SPLIT": [0.01, -0.80, 0.02],      # 5:1 split, reference knows it
                        "CRASH": [0.0, -0.502, 0.0],       # genuine crash near a 2:1 ratio, reference agrees: kept
                        "GONE": [0.0, 1 / 2 * 1.02 - 1, 0.0],  # 1:1 bonus, no reference: snapped
                        "ODD": [0.0, -0.47, 0.0]}, index=idx)  # no reference, no clean ratio: kept
    ref = pd.DataFrame({"SPLIT": [0.01, 0.003, 0.02], "CRASH": [0.0, -0.50, 0.0]}, index=idx)
    fixed, log = fix_corporate_actions(ret, ref)
    assert fixed.loc["2020-01-02", "SPLIT"] == pytest.approx(0.003)
    assert fixed.loc["2020-01-02", "CRASH"] == pytest.approx(-0.502)
    assert fixed.loc["2020-01-02", "GONE"] == pytest.approx(0.02)
    assert fixed.loc["2020-01-02", "ODD"] == pytest.approx(-0.47)
    assert sorted(log["method"]) == ["ratio", "reference"]


def test_returns_panel_keeps_company_shares_only():
    rows = [("2020-01-01", "ABC", "EQ", "INE001A01011", 10, 9, 5), ("2020-01-01", "GOLDBEES", "EQ", "INF204K01HY3", 40, 40, 5)]
    long = pd.DataFrame(rows, columns=["date", "symbol", "series", "isin", "close", "prevclose", "value"])
    long["date"] = pd.to_datetime(long["date"])
    ret, _ = returns_panel(long)
    assert list(ret.columns) == ["ABC"]
