"""Claude via the local `claude` CLI, on the founder's Claude Code login (no API key).

ANTHROPIC_API_KEY is removed from the child env so the CLI never bills an API key instead.
"""
from __future__ import annotations

import json
import os
import subprocess

TRANSLATE_SYSTEM = (
    "You are a precise translator. Translate the user's text into English faithfully. "
    "Keep every number, name, unit and date exactly. Add no commentary, notes or summary."
)


def ask_claude(
    prompt: str,
    *,
    system: str | None = None,
    model: str | None = None,
    timeout: int = 300,
    runner=subprocess.run,
) -> str:
    args = ["claude", "-p", "--output-format", "json"]
    if system:
        args += ["--system-prompt", system]
    if model:
        args += ["--model", model]
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    try:
        proc = runner(args, input=prompt, capture_output=True, encoding="utf-8", timeout=timeout, env=env)
    except FileNotFoundError as e:
        raise RuntimeError("claude CLI not found on PATH") from e
    if proc.returncode != 0:
        raise RuntimeError(f"claude exited {proc.returncode}: {proc.stderr}")
    obj = json.loads(proc.stdout)
    if obj.get("is_error"):
        raise RuntimeError(f"claude returned an error: {obj.get('result')}")
    return obj["result"]


def translate(text: str, source_lang: str = "Chinese", *, runner=subprocess.run) -> str:
    return ask_claude(f"Translate this {source_lang} text:\n\n{text}", system=TRANSLATE_SYSTEM, runner=runner)
