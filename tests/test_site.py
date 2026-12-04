from pathlib import Path

import pytest

from apexlab.site import build_site_docs

CHINESE = "比亚迪 2023 年报：营业收入与毛利率\n"


def study(root: Path, name: str, status: str | None, track="markets", title="T"):
    d = root / "studies" / name
    (d / "output").mkdir(parents=True)
    fm = "" if status is None else f"---\ntitle: {title}\ntrack: {track}\nregion: india\ndate: 2026-12-05\nstatus: {status}\nai_assisted: true\n---\n"
    (d / "README.md").write_text(fm + f"# {title}\n\n![chart](output/chart.png)\n", encoding="utf-8")
    (d / "output" / "chart.png").write_bytes(b"\x89PNG fake")
    return d


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "site_src").mkdir()
    (tmp_path / "site_src" / "index.md").write_text("# Home\n", encoding="utf-8")
    study(tmp_path, "001-momentum", "published", title="Momentum")
    study(tmp_path, "002-draft", "draft")
    study(tmp_path, "003-nofm", None)
    study(tmp_path, "004-byd", "published", track="business", title="BYD")
    (tmp_path / "notes" / "china").mkdir(parents=True)
    (tmp_path / "notes" / "china" / "byd.md").write_text(CHINESE, encoding="utf-8")
    (tmp_path / "notes" / "_template.md").write_text("template", encoding="utf-8")
    return tmp_path


def test_only_published_included(repo):
    out = repo / "build"
    assert build_site_docs(repo, out) == ["001-momentum", "004-byd"]
    assert (out / "studies" / "001-momentum.md").exists()
    assert not (out / "studies" / "002-draft.md").exists()
    assert (out / "index.md").exists()


def test_outputs_copied_and_links_rewritten(repo):
    out = repo / "build"
    build_site_docs(repo, out)
    assert (out / "studies" / "001-momentum" / "chart.png").read_bytes() == b"\x89PNG fake"
    assert "](001-momentum/chart.png)" in (out / "studies" / "001-momentum.md").read_text(encoding="utf-8")


def test_index_groups_by_track(repo):
    out = repo / "build"
    build_site_docs(repo, out)
    idx = (out / "studies" / "index.md").read_text(encoding="utf-8")
    assert idx.index("## Markets") < idx.index("[Momentum](001-momentum.md)")
    assert idx.index("## Business") < idx.index("[BYD](004-byd.md)")


def test_missing_frontmatter_treated_as_draft(repo, capsys):
    build_site_docs(repo, repo / "build")
    assert "003-nofm" in capsys.readouterr().out


def test_chinese_text_survives(repo):
    out = repo / "build"
    build_site_docs(repo, out)
    src = (repo / "notes" / "china" / "byd.md").read_bytes()
    assert (out / "notes" / "china" / "byd.md").read_bytes() == src


def test_underscore_notes_not_published(repo):
    out = repo / "build"
    build_site_docs(repo, out)
    assert not (out / "notes" / "_template.md").exists()


def test_rebuild_wipes_stale_files(repo):
    out = repo / "build"
    build_site_docs(repo, out)
    (out / "stale.md").write_text("old", encoding="utf-8")
    build_site_docs(repo, out)
    assert not (out / "stale.md").exists()


def test_raw_csv_outputs_not_published(repo):
    (repo / "studies" / "001-momentum" / "output" / "prices.csv").write_text("date,close\n", encoding="utf-8")
    out = repo / "build"
    build_site_docs(repo, out)
    assert not (out / "studies" / "001-momentum" / "prices.csv").exists()
