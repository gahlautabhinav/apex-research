import json
import subprocess

import pytest

from apexlab.llm import ask_claude, translate


class FakeRunner:
    def __init__(self, stdout='{"result": "hi", "is_error": false}', returncode=0, exc=None):
        self.stdout, self.returncode, self.exc = stdout, returncode, exc
        self.calls = []

    def __call__(self, args, **kw):
        self.calls.append((args, kw))
        if self.exc:
            raise self.exc
        return subprocess.CompletedProcess(args, self.returncode, stdout=self.stdout, stderr="boom")


def test_returns_result():
    run = FakeRunner()
    assert ask_claude("hello", runner=run) == "hi"
    args, kw = run.calls[0]
    assert args[:4] == ["claude", "-p", "--output-format", "json"]
    assert kw["input"] == "hello"
    assert kw["encoding"] == "utf-8"


def test_api_key_stripped(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-pass")
    run = FakeRunner()
    ask_claude("x", runner=run)
    assert "ANTHROPIC_API_KEY" not in run.calls[0][1]["env"]


def test_system_and_model_flags():
    run = FakeRunner()
    ask_claude("x", system="be terse", model="sonnet", runner=run)
    args = run.calls[0][0]
    assert args[args.index("--system-prompt") + 1] == "be terse"
    assert args[args.index("--model") + 1] == "sonnet"


def test_is_error_raises():
    with pytest.raises(RuntimeError):
        ask_claude("x", runner=FakeRunner(stdout=json.dumps({"result": "no", "is_error": True})))


def test_nonzero_exit_raises_with_stderr():
    with pytest.raises(RuntimeError, match="boom"):
        ask_claude("x", runner=FakeRunner(returncode=1, stdout=""))


def test_missing_cli_raises():
    with pytest.raises(RuntimeError, match="not found"):
        ask_claude("x", runner=FakeRunner(exc=FileNotFoundError()))


def test_translate_sends_text_on_stdin():
    run = FakeRunner()
    translate("比亚迪 2023 年报", runner=run)
    args, kw = run.calls[0]
    assert "比亚迪 2023 年报" in kw["input"]
    assert "--system-prompt" in args
