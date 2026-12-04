import os

import pytest

from apexlab.data.prices import load_prices

pytestmark = pytest.mark.skipif(os.environ.get("APEX_LIVE") != "1", reason="set APEX_LIVE=1 for network tests")


def test_live_reliance(tmp_path):
    out = load_prices(["RELIANCE"], "2024-01-01", "2024-03-01", cache_dir=tmp_path)
    assert len(out) > 30
    assert not out.isna().any().any()
