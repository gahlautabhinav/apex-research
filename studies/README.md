# Studies

One folder per study: `NNN-slug/README.md` (the write-up) and `run.py` (its code).

- New: `.venv/Scripts/python -m apexlab new <slug> --title "..." --track markets|macro|business|craft --region india|china|both`
- Reproduce: `.venv/Scripts/python -m apexlab run studies/<NNN-slug>`

The template lives in `apexlab/templates/`. Set `status: published` in a study's frontmatter to put it on the site.
