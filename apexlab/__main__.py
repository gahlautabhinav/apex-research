"""CLI: `python -m apexlab new|run|site|vault ...`."""
from __future__ import annotations

import argparse
from pathlib import Path

from apexlab.site import build_site_docs
from apexlab.studies import REGIONS, TRACKS, new_study, run_study
from apexlab.vault import build_vault


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="apexlab")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_new = sub.add_parser("new", help="scaffold a new study")
    p_new.add_argument("slug")
    p_new.add_argument("--title", required=True)
    p_new.add_argument("--track", required=True, choices=sorted(TRACKS))
    p_new.add_argument("--region", required=True, choices=sorted(REGIONS))
    p_new.add_argument("--root", default="studies")

    p_run = sub.add_parser("run", help="reproduce a study's outputs")
    p_run.add_argument("study_dir")

    sub.add_parser("site", help="collect published studies + notes into build/site_docs")

    p_vault = sub.add_parser("vault", help="refresh the private Obsidian vault (Home, study notes, Bases)")
    p_vault.add_argument("--out", required=True, help="vault folder, e.g. ../apex-stock/ApexLab")

    a = parser.parse_args(argv)
    if a.cmd == "new":
        print(new_study(a.slug, title=a.title, track=a.track, region=a.region, root=Path(a.root)))
    elif a.cmd == "run":
        print(run_study(Path(a.study_dir)))
    elif a.cmd == "site":
        published = build_site_docs(Path("."), Path("build/site_docs"))
        print(f"site docs built: {len(published)} published studies")
    elif a.cmd == "vault":
        notes = build_vault(Path("."), Path(a.out))
        print(f"vault refreshed: {len(notes)} studies -> {a.out}")


if __name__ == "__main__":
    main()
