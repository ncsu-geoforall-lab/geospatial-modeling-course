# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Source for the NCSU GIS/MEA582 "Geospatial Modeling and Analysis" course website
(https://ncsu-geoforall-lab.github.io/geospatial-modeling-course). It is a
Quarto website: content is `.qmd` pages, reveal.js lecture decks and Jupyter
notebooks under `course/`. The layout mirrors the sister course
`gis-584-uas-course`.

## Build

```bash
quarto preview    # dev server
quarto render     # full render into docs/
```

`docs/` is generated and gitignored; never edit or commit it. Publishing is
automatic: pushing to `main` runs `.github/workflows/publish.yml`, which
renders with the `production` profile and deploys `docs/` to the `gh-pages`
branch. Pull requests run `pr-check.yml` (render, internal link check,
pre-commit).

## How the site is put together

- `_quarto.yml`: navbar, explicit sidebar tree (not generated from a glob),
  footer, resources. `_variables.yml`: term, syllabus and Moodle links, GRASS
  version, used through `{{< var ... >}}`. Shortcodes are not expanded in the
  footer, so the Moodle link is repeated there.
- `course/schedule.qmd` is a listing built from the frontmatter (`date`,
  `topic`, `activity`, `title`, `assignment-due-date`) of
  `course/topics/*/part_*.qmd` and `assignments/assignment_*.qmd`, plus
  `course/content/special_dates.yml`. `course/topics/index.qmd` lists topic
  `index.qmd` pages by `order`.
- `filters/grass-module.lua` turns `[r.mapcalc]{.module}` into a link to the
  tool's GRASS manual page (base URL: `grass-manual-url` in `_quarto.yml`).
  Use that markup whenever mentioning a GRASS tool.
- `aliases:` in page frontmatter and `tools/legacy_paths.py` (post-render)
  keep the pre-Quarto URLs working (`/topics/*.html`, `/grass/*.html`,
  `/lectures/*.html`, `/grass/data/*`, `/resources/*`). Notebooks and outside
  sites still link to those; do not remove them.

## Content layout

- `course/topics/topic_N_<name>/`: `index.qmd`, `part_<letter>_<slug>.qmd`,
  `lectures/lecture_N<letter>.qmd`, `assignments/` and `images/`.
- `assignments/`: `assignment_N.qmd` (homework statement), parallel
  instructions per software (`grass_*.qmd`, `arcpro_*.qmd`, `arcgis_*.qmd`;
  the GRASS versions are the primary, actively maintained ones), the
  notebooks (`*_Tutorial.ipynb`, `*_Assignment.ipynb`, `inputs/`,
  `notebooks.qmd`) and `data/` (text files students download).
- `course/project_titles/`: one page per past term.
- `course/resources/`: report templates, notes, reference pages.

Full conventions and the frontmatter schema are in `CONTRIBUTING.md`.

## Tests

- Command examples in GRASS assignment pages are fenced `bash` blocks and are
  machine-readable. `tests/run_track1.sh [page]` runs them in a fresh mapset
  of `nc_spm_08_grass7` (in `~/grassdata` or `$GRASSDATA`) and writes maps and
  logs to `tests/output/track1/`. Expected failures are listed with reasons in
  `tests/known_failures.tsv`.
- `python tests/run_notebooks.py [name]` executes the notebooks on temporary
  copies (Colab install cells skipped).
- `.github/workflows/test-assignments.yml` runs both in the
  `osgeo/grass-gis` image weekly and on pull requests that touch assignments.
- `tools/compare_text.py` compares visible text between two rendered sites.

## Maintenance workflows (from README)

- Per-semester updates: `_variables.yml`, schedule dates in frontmatter and
  `special_dates.yml`, and everything tagged with the class `term-changes`
  (`grep -IrnE term-changes --exclude=README.md --exclude-dir={docs,.git,.quarto}`).
- GRASS version bumps: `_variables.yml`, `grass-manual-url` in `_quarto.yml`,
  the image tag in the test workflow and `.devcontainer/Dockerfile`, then grep
  for bare `X.Y` version mentions.

## Conventions

- Write "GRASS", never "GRASS GIS".
- Course content is not reworded without the instructor's approval; structural
  changes move text, they do not edit it.
- Content license is CC BY-SA 4.0; copyright years live in README, the footer
  in `_quarto.yml` and the lecture deck footers, and are updated together each
  calendar year.
