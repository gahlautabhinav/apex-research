"""Builds the founder's private Obsidian vault from the studies in this repo.

`python -m apexlab vault --out <vault dir>` regenerates the dynamic parts: Home.md, one note per
study (+ its results and charts), the Bases and the theme. Every study note keeps the text under
'## My notes'. Hand-maintained folders (Concepts, Papers, Data Sources, Lab, Markets, Journal, ...)
are only read (for progress counts), never written.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from apexlab.studies import read_frontmatter

THEME = Path(__file__).parent / "templates" / "vault.css"
MY_NOTES = "\n## My notes\n"


def _write_if_changed(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def _my_notes(path: Path) -> str:
    if not path.exists():
        return ""
    parts = path.read_text(encoding="utf-8").split(MY_NOTES, 1)
    return parts[1] if len(parts) == 2 else ""


def _props(folder: Path) -> list[dict]:
    out = []
    for f in sorted(folder.glob("*.md")) if folder.exists() else []:
        fm = read_frontmatter(f) or {}
        out.append({**fm, "_name": f.stem})
    return out


def _pct(x) -> str:
    return f"{x * 100:.1f}%" if isinstance(x, (int, float)) else "—"


def _study(d: Path) -> dict:
    fm = read_frontmatter(d / "README.md") or {}
    text = (d / "README.md").read_text(encoding="utf-8")
    sections = re.split(r"^## ", text, flags=re.M)[1:]
    open_founder = [s.split("\n", 1)[0].strip() for s in sections if "FOUNDER:" in s]
    hj = d / "output" / "headline.json"
    data = json.loads(hj.read_text(encoding="utf-8")) if hj.exists() else {}
    num, slug = d.name.split("-", 1)
    return {"dir": d, "num": num, "slug": slug, "fm": fm, "open": open_founder, "data": data,
            "title": fm.get("title", slug), "stem": f"{num} {fm.get('title', slug)}".replace(":", " -")}


def _study_note(s: dict, attachments: list[str], my_notes: str) -> str:
    fm, h = s["fm"], s["data"].get("headline", {})
    surv, ext = s["data"].get("survivorship", {}), s["data"].get("external", {})
    keys = {"net_cagr": h.get("net_cagr"), "ew_cagr": h.get("ew_cagr"), "dsr_excess": h.get("deflated_sharpe_excess"),
            "holdout_psr": h.get("psr_excess_holdout"), "survivorship_bias": (surv.get("biased_mom_cagr", 0) - h["net_cagr"]) if surv and "net_cagr" in h else None,
            "corr_external": ext.get("corr_wl_wml")}
    props = [f"study: \"{s['num']}\"", f"title: \"{s['title']}\"", f"status: {fm.get('status', 'draft')}",
             f"track: {fm.get('track', '')}", f"region: {fm.get('region', '')}", f"date: {fm.get('date', '')}",
             f"founder_todo: {len(s['open'])}"]
    props += [f"{k}: {round(v, 4)}" for k, v in keys.items() if isinstance(v, (int, float))]
    concepts, papers = fm.get("concepts", []) or [], fm.get("papers", []) or []
    lines = ["---", *props, "tags: [study]", "cssclasses: [ax-note]", "---", "",
             f"> [!abstract] {s['title']}",
             f"> `{fm.get('track', '')}` · `{fm.get('region', '')}` · status **{fm.get('status', 'draft')}** · "
             f"write-up: `studies/{s['dir'].name}/README.md` in apex-research", ""]
    if h:
        lines += ["## Headline", "",
                  f"- Strategy net CAGR **{_pct(h.get('net_cagr'))}** vs equal-weight {_pct(h.get('ew_cagr'))}",
                  f"- In-sample {_pct(h.get('in_sample_cagr'))} vs {_pct(h.get('in_sample_ew_cagr'))} · holdout {_pct(h.get('holdout_cagr'))} vs {_pct(h.get('holdout_ew_cagr'))}"]
        if keys["dsr_excess"] is not None:
            lines.append(f"- Deflated Sharpe of excess (skill test): **{keys['dsr_excess']:.3f}** · holdout excess PSR {keys['holdout_psr']:.3f}")
        if keys["survivorship_bias"] is not None:
            lines.append(f"- Survivorship bias measured: **+{_pct(keys['survivorship_bias'])}/yr** if you use today's index members")
        if keys["corr_external"] is not None:
            lines.append(f"- External check: correlation {keys['corr_external']:.2f} with IIM-A momentum factor")
        lines.append("")
    lines += ["## Your sections still to write", ""]
    label = {"Results": "Interpretation of results"}
    lines += [f"- [ ] {label.get(sec, sec)}" for sec in s["open"]] or ["- [x] all founder sections written"]
    lines += ["", "> [!tip] Write them in the study README (apex-research), not here. Use **My notes** below for thinking.", ""]
    if concepts or papers:
        lines += ["## Linked knowledge", ""]
        lines += [f"- [[Concepts/{c}]]" for c in concepts] + [f"- [[Papers/{p}]]" for p in papers] + [""]
    if attachments:
        lines += ["## Charts", ""] + [f"![[Attachments/{a}]]" for a in attachments] + [""]
    lines += ["## Full results", "", f"![[Studies/{s['stem']} — Results]]", ""]
    return "\n".join(lines) + MY_NOTES + my_notes


def _home(studies: list[dict], vault: Path, now: datetime) -> str:
    concepts, papers = _props(vault / "Concepts"), _props(vault / "Papers")
    learned = sum(1 for c in concepts if c.get("learned") is True)
    verified = sum(1 for p in papers if str(p.get("verified", "")).lower() == "yes")
    todo = sum(len(s["open"]) for s in studies)
    published = sum(1 for s in studies if s["fm"].get("status") == "published")

    def kpi(n, label, sub=""):
        return f'<div class="ax-kpi"><div class="ax-kpi-n">{n}</div><div class="ax-kpi-l">{label}</div><div class="ax-kpi-s">{sub}</div></div>'

    cards = []
    for s in studies:
        h = s["data"].get("headline", {})
        cards.append(f'<div class="ax-card"><div class="ax-card-tag">{s["num"]} · {s["fm"].get("track", "")} · {s["fm"].get("status", "draft")}</div>'
                     f'<div class="ax-card-title">{s["title"]}</div>'
                     f'<div class="ax-card-body">net {_pct(h.get("net_cagr"))} vs EW {_pct(h.get("ew_cagr"))} · {len(s["open"])} founder sections open</div></div>')
    lines = ["---", "cssclasses: [ax-dash]", "---", "",
             f'<div class="ax-hero"><div class="ax-hero-tag">// research lab · economics · quant · business</div>'
             f'<div class="ax-hero-title">Abhinav\'s Research Lab</div>'
             f'<div class="ax-hero-sub">India + China · updated {now:%d %b %Y %H:%M}</div></div>', "",
             '<div class="ax-kpis">' + kpi(len(studies), "Studies", f"{published} published")
             + kpi(f"{learned}/{len(concepts)}", "Concepts learned", "tick `learned` in a concept")
             + kpi(f"{verified}/{len(papers)}", "Papers verified", "claims checked vs source")
             + kpi(todo, "Your sections open", "question · hypothesis · interpretation · so what") + "</div>", "",
             "## 🔬 Studies", "", '<div class="ax-grid">' + "".join(cards) + "</div>", "",
             "![[Studies.base#All studies]]", "",
             "## 🧠 Concepts", "", "![[Concepts.base#To learn]]", "",
             "## 📄 Papers", "", "![[Papers.base#All papers]]", "",
             "## 🧭 Lab", "",
             "- [[Learning Path]]: the self-built degree, mapped to studies",
             "- [[Lab/Decisions]] · [[Lab/Lessons]] · [[Lab/Open Questions]]",
             "- [[Markets/India vs China]] · Data: [[Data Sources/NSE bhavcopy]], [[Data Sources/IIM-A factor library]]",
             "- Daily thinking goes in `Journal/` (Obsidian daily note)", ""]
    return "\n".join(lines)


BASES = {
    "Studies.base": """filters:
  and:
    - file.inFolder("Studies")
    - file.hasTag("study")
views:
  - type: table
    name: All studies
    order: [study, file.name, status, track, region, net_cagr, ew_cagr, dsr_excess, founder_todo]
""",
    "Concepts.base": """filters:
  and:
    - file.inFolder("Concepts")
views:
  - type: table
    name: To learn
    order: [file.name, area, level, learned]
    sort:
      - property: learned
        direction: ASC
""",
    "Papers.base": """filters:
  and:
    - file.inFolder("Papers")
views:
  - type: table
    name: All papers
    order: [file.name, year, region, verified, finding]
""",
}

OBSIDIAN = {
    "appearance.json": {"theme": "obsidian", "accentColor": "#f5b942", "enabledCssSnippets": ["apexlab"]},
    "app.json": {"showInlineTitle": False, "readableLineLength": False, "livePreview": True},
    "core-plugins.json": {k: True for k in ["file-explorer", "global-search", "switcher", "graph", "backlink", "outgoing-link",
                                             "tag-pane", "properties", "page-preview", "daily-notes", "templates", "note-composer",
                                             "command-palette", "bookmarks", "outline", "word-count", "file-recovery", "bases"]},
    "bookmarks.json": {"items": [{"type": "file", "ctime": 0, "path": "Home.md", "title": "Home"},
                                 {"type": "file", "ctime": 0, "path": "Learning Path.md", "title": "Learning Path"}]},
    "daily-notes.json": {"folder": "Journal", "format": "YYYY-MM-DD"},
}


def build_vault(repo: Path, vault: Path, now: datetime | None = None) -> list[str]:
    """Regenerate Home, study notes, results, charts, Bases and theme. Returns the study note names."""
    repo, vault = Path(repo), Path(vault)
    ob = vault / ".obsidian"
    (ob / "snippets").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(THEME, ob / "snippets" / "apexlab.css")
    for name, val in OBSIDIAN.items():  # written once: never clobber the user's settings
        if not (ob / name).exists():
            (ob / name).write_text(json.dumps(val, indent=2), encoding="utf-8")

    studies = [_study(d) for d in sorted((repo / "studies").glob("[0-9][0-9][0-9]-*")) if (d / "README.md").exists()]
    for s in studies:
        out = s["dir"] / "output"
        attachments = []
        for img in sorted(out.glob("*.png")) + sorted(out.glob("*.svg")):
            name = f"{s['num']}-{img.name}"
            (vault / "Attachments").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(img, vault / "Attachments" / name)
            attachments.append(name)
        if (out / "results.md").exists():
            _write_if_changed(vault / "Studies" / f"{s['stem']} — Results.md", (out / "results.md").read_text(encoding="utf-8"))
        note = vault / "Studies" / f"{s['stem']}.md"
        _write_if_changed(note, _study_note(s, attachments, _my_notes(note)))
    for name, text in BASES.items():
        _write_if_changed(vault / name, text)
    _write_if_changed(vault / "Home.md", _home(studies, vault, now or datetime.now()))
    return [s["stem"] for s in studies]
