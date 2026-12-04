import os

import pytest

from apexlab.llm import ask_claude

pytestmark = pytest.mark.skipif(os.environ.get("APEX_LIVE") != "1", reason="set APEX_LIVE=1 for network tests")


def test_live_claude():
    assert "ok" in ask_claude("Reply with exactly: ok").lower()
