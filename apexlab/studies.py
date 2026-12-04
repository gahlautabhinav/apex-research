"""Study scaffolding (`new_study`) and the one-command reproduce runner (`run_study`)."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import re
from pathlib import Path

import yaml

TRACKS = {"markets", "macro", "business", "craft"}
REGIONS = {"india", "china", "both"}
SECTIONS = ["Question", "Hypothesis", "Data", "Method", "Results", "Robustness", "So what", "Limitations"]
TEMPLATES = Path(__file__).parent / "templates"
_FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)


def read_frontmatter(path: Path) -> dict | None:
    """Parsed YAML frontmatter of a markdown file, or None if it has none."""
    m = _FRONTMATTER.match(Path(path).read_text(encoding="utf-8"))
    return yaml.safe_load(m.group(1)) if m else None


def new_study(
    slug: str,
    *,
    title: str,
    track: str,
    region: str,
    root: Path = Path("studies"),
    today: str | None = None,
) -> Path:
    if not re.fullmatch(r"[a-z0-9-]+", slug):
        raise ValueError(f"slug must match [a-z0-9-]+, got {slug!r}")
    if track not in TRACKS:
        raise ValueError(f"track must be one of {sorted(TRACKS)}, got {track!r}")
    if region not in REGIONS:
        raise ValueError(f"region must be one of {sorted(REGIONS)}, got {region!r}")

    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    numbers = [int(p.name[:3]) for p in root.iterdir() if p.is_dir() and re.match(r"\d{3}-", p.name)]
    study = root / f"{max(numbers, default=0) + 1:03d}-{slug}"
    study.mkdir()

    readme = (TEMPLATES / "study_README.md").read_text(encoding="utf-8")
    for k, v in {
        "title": json.dumps(title, ensure_ascii=False),  # a JSON string is a valid YAML scalar
        "title_text": title,
        "track": track,
        "region": region,
        "date": json.dumps(today or dt.date.today().isoformat()),
        "dir": study.name,
    }.items():
        readme = readme.replace("{{" + k + "}}", v)
    (study / "README.md").write_text(readme, encoding="utf-8")
    (study / "run.py").write_text((TEMPLATES / "study_run.py").read_text(encoding="utf-8"), encoding="utf-8")
    return study


def run_study(study_dir: Path) -> Path:
    """Import `study_dir/run.py` and call `main(study_dir / "output")`."""
    study_dir = Path(study_dir)
    spec = importlib.util.spec_from_file_location(f"study_{study_dir.name.replace('-', '_')}", study_dir / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    out = study_dir / "output"
    out.mkdir(parents=True, exist_ok=True)
    module.main(out)
    return out
