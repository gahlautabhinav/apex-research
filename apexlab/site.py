"""Collect published studies, notes and static pages into a MkDocs docs folder."""
from __future__ import annotations

import shutil
from pathlib import Path

from apexlab.studies import read_frontmatter

TRACK_TITLES = {"markets": "Markets", "macro": "Macro & policy", "business": "Business & industry", "craft": "Hedge-fund craft"}
ASSETS = {".png", ".svg"}  # charts only: raw data (CSV etc.) is never republished (spec §9b)


def build_site_docs(root: Path = Path("."), out: Path = Path("build/site_docs")) -> list[str]:
    root, out = Path(root), Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    if (root / "site_src").is_dir():
        shutil.copytree(root / "site_src", out, dirs_exist_ok=True)

    published: list[tuple[str, dict]] = []
    for d in sorted((root / "studies").glob("[0-9][0-9][0-9]-*")):
        readme = d / "README.md"
        if not readme.exists():
            continue
        fm = read_frontmatter(readme)
        if fm is None:
            print(f"warning: {d.name}/README.md has no frontmatter; treated as draft")
            continue
        if fm.get("status") != "published":
            continue
        dest = out / "studies"
        dest.mkdir(exist_ok=True)
        text = readme.read_text(encoding="utf-8").replace("](output/", f"]({d.name}/")
        (dest / f"{d.name}.md").write_text(text, encoding="utf-8")
        for f in (d / "output").glob("*"):
            if f.suffix.lower() in ASSETS:
                (dest / d.name).mkdir(exist_ok=True)
                shutil.copy2(f, dest / d.name / f.name)
        published.append((d.name, fm))

    lines = ["# Studies", ""]
    for track, heading in TRACK_TITLES.items():
        rows = [(n, fm) for n, fm in published if fm.get("track") == track]
        if rows:
            lines += [f"## {heading}", ""]
            lines += [f"- [{fm['title']}]({n}.md) — {fm.get('region', '')}, {fm.get('date', '')}" for n, fm in rows]
            lines.append("")
    (out / "studies").mkdir(exist_ok=True)
    (out / "studies" / "index.md").write_text("\n".join(lines), encoding="utf-8")

    notes = root / "notes"
    if notes.is_dir():
        for f in notes.rglob("*"):
            if f.is_file() and not f.name.startswith("_"):
                target = out / "notes" / f.relative_to(notes)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, target)  # byte copy: Chinese text survives untouched
    return [n for n, _ in published]
