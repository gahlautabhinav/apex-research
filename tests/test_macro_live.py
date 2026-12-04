import os

import pytest

from apexlab.data.macro import fred, worldbank

pytestmark = pytest.mark.skipif(os.environ.get("APEX_LIVE") != "1", reason="set APEX_LIVE=1 for network tests")


def test_live_worldbank():
    df = worldbank("NY.GDP.MKTP.KD.ZG", ["IND", "CHN"], 2015, 2020)
    assert len(df) == 6


def test_live_fred():
    assert len(fred("DEXINUS")) > 0
