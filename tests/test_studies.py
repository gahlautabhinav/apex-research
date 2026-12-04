import subprocess
import sys

import pytest

from apexlab.studies import SECTIONS, new_study, read_frontmatter, run_study


def make(tmp_path, slug="momentum", **kw):
    args = dict(title="Momentum on NSE: does it survive costs?", track="markets", region="india", root=tmp_path, today="2026-12-05")
    args.update(kw)
    return new_study(slug, **args)


def test_numbering_increments(tmp_path):
    a = make(tmp_path, "a")
    b = make(tmp_path, "b")
    assert a.name == "001-a" and b.name == "002-b"


def test_template_dir_ignored_in_numbering(tmp_path):
    (tmp_path / "_template").mkdir()
    assert make(tmp_path, "a").name == "001-a"


def test_frontmatter_filled(tmp_path):
    fm = read_frontmatter(make(tmp_path) / "README.md")
    assert fm == {
        "title": "Momentum on NSE: does it survive costs?",
        "track": "markets",
        "region": "india",
        "date": "2026-12-05",
        "status": "draft",
        "ai_assisted": True,
    }


def test_sections_in_order(tmp_path):
    text = (make(tmp_path) / "README.md").read_text(encoding="utf-8")
    positions = [text.index(f"## {s}\n") for s in SECTIONS]
    assert positions == sorted(positions)
    assert SECTIONS == ["Question", "Hypothesis", "Data", "Method", "Results", "Robustness", "So what", "Limitations"]


def test_founder_markers_and_disclaimer(tmp_path):
    text = (make(tmp_path) / "README.md").read_text(encoding="utf-8")
    assert text.count("<!-- FOUNDER: write this yourself") == 4
    assert "Research and education only, not investment advice. The author is not SEBI-registered." in text
    assert "python -m apexlab run studies/001-momentum" in text


def test_bad_track_raises(tmp_path):
    with pytest.raises(ValueError, match="track"):
        make(tmp_path, track="crypto")


def test_bad_region_raises(tmp_path):
    with pytest.raises(ValueError, match="region"):
        make(tmp_path, region="usa")


def test_bad_slug_raises(tmp_path):
    with pytest.raises(ValueError, match="slug"):
        make(tmp_path, slug="Bad Slug")


def test_read_frontmatter_none_without_block(tmp_path):
    p = tmp_path / "x.md"
    p.write_text("# no frontmatter\n", encoding="utf-8")
    assert read_frontmatter(p) is None


def test_run_study_calls_main(tmp_path):
    d = make(tmp_path)
    (d / "run.py").write_text(
        "from pathlib import Path\n\ndef main(out: Path) -> None:\n    (out / 'x.txt').write_text('ok')\n",
        encoding="utf-8",
    )
    out = run_study(d)
    assert out == d / "output" and (out / "x.txt").read_text() == "ok"


def test_cli_new(tmp_path):
    r = subprocess.run(
        [sys.executable, "-m", "apexlab", "new", "rbi-rates", "--title", "RBI", "--track", "macro",
         "--region", "india", "--root", str(tmp_path)],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "001-rbi-rates" / "README.md").exists()
