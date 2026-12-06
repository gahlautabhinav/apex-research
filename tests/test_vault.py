import json
from pathlib import Path

from apexlab.vault import build_vault

README = """---
title: "Test study"
track: markets
region: india
date: "2026-12-06"
status: draft
ai_assisted: true
concepts: [Momentum]
---

# Test study

## Question

<!-- FOUNDER: write this yourself -->

## Results

Numbers.
"""


def make_repo(root: Path) -> Path:
    s = root / "studies" / "001-test"
    (s / "output").mkdir(parents=True)
    (s / "README.md").write_text(README, encoding="utf-8")
    (s / "output" / "results.md").write_text("# Results\n\n| a | b |\n", encoding="utf-8")
    (s / "output" / "equity.png").write_bytes(b"png")
    (s / "output" / "headline.json").write_text(json.dumps({"headline": {"net_cagr": 0.258, "ew_cagr": 0.156}}), encoding="utf-8")
    return root


def test_build_writes_home_study_note_and_keeps_my_notes(tmp_path):
    repo, vault = make_repo(tmp_path / "repo"), tmp_path / "vault"
    build_vault(repo, vault)
    note = vault / "Studies" / "001 Test study.md"
    text = note.read_text(encoding="utf-8")
    assert "net_cagr: 0.258" in text and "[[Concepts/Momentum]]" in text
    assert "- [ ] Question" in text  # founder section still open
    assert (vault / "Attachments" / "001-equity.png").exists()
    assert (vault / "Studies" / "001 Test study — Results.md").exists()
    assert "Test study" in (vault / "Home.md").read_text(encoding="utf-8")

    note.write_text(text + "my own thinking\n", encoding="utf-8")
    (vault / "Concepts").mkdir(exist_ok=True)
    (vault / "Concepts" / "Momentum.md").write_text("hand written", encoding="utf-8")
    build_vault(repo, vault)
    assert note.read_text(encoding="utf-8").endswith("## My notes\nmy own thinking\n")
    assert (vault / "Concepts" / "Momentum.md").read_text(encoding="utf-8") == "hand written"
