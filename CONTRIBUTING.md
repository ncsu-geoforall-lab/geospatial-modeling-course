# Contributing

Conventions for maintaining the GIS/MEA 582 course site. File naming and
frontmatter are load-bearing: the schedule and the topics index are generated
from them.

## Topic layout

Every topic lives in `course/topics/topic_N_<name>/` with this shape
(`topic_3_geospatial_analysis` is the canonical example):

```
topic_N_<name>/
  index.qmd                       # topic landing page (title, description, order)
  part_a_<slug>.qmd               # content pages, one per week
  part_b_<slug>.qmd
  lectures/lecture_Na.qmd         # Reveal.js decks
  assignments/assignment_N.qmd    # homework statement
  assignments/grass_<slug>.qmd    # instructions per software
  assignments/arcpro_<slug>.qmd
  assignments/arcgis_<slug>.qmd
  assignments/notebooks.qmd       # notebook track: links and requirements
  assignments/*.ipynb, inputs/    # notebooks and their input files
  assignments/data/               # text files students download
  images/                         # webp
```

- `part_*.qmd` and `assignments/assignment_*.qmd` appear on the schedule.
  Anything else uses a different prefix and stays off it.
- Lecture decks always sit at `course/topics/topic_N_x/lectures/` (depth 4) so
  `theme: [simple, ../../../../theme.scss]` works, and every deck carries a
  `footer:` with a `[Return Home](../part_<x>_<slug>.qmd)` link because Reveal
  output has no site navigation.
- Pages that existed before the Quarto migration keep their old URL through
  `aliases:` in the frontmatter. Do not remove those.

## Frontmatter schema

Dates are `M/D/YYYY` (no 2-digit years, no zero padding).

| Page type | Required fields |
|---|---|
| `part_*.qmd` | `topic`, `title`, `date`, `activity`, `assignment-due-date` |
| `assignments/assignment_*.qmd` | `topic`, `title`, `date`, `activity: Assignment Due`, `assignment-due-date` |
| topic `index.qmd` | `title`, `description`, `order` |
| everything else | `title` only |

- `activity:` is one of: `Lecture`, `Lab`, `Lecture & Lab`, `Assignment Due`,
  `Project`, `No Class`.
- One-off dates (holidays, project milestones) go in
  `course/content/special_dates.yml` with the same fields.

## Writing conventions

- GRASS tools: `[r.mapcalc]{.module}`. The filter in
  `filters/grass-module.lua` links it to the manual.
- Questions students answer in their report: `[...]{.question}`.
- Command examples are fenced `bash` blocks and are run by the tests
  (`tests/qmd2tests.py`). Use ```` ``` {.bash run="no"} ```` for a block that
  must not be run and ```` ``` {.text file="name.txt"} ```` for the content of
  a text file the following commands read.
- Semester-specific links take the class `.term-changes` and, where possible,
  their value from `_variables.yml`.
- Write "GRASS", never "GRASS GIS".

## Adding a page

1. Create the file following the layout and schema above.
2. Add it to the explicit sidebar tree in `_quarto.yml` (the sidebar is not
   generated from a glob).
3. Link it from the topic's `index.qmd`.
4. `quarto render` and check the schedule and sidebar.

## Build and test

```bash
uv venv && uv pip install -r requirements.txt   # once
source .venv/bin/activate
quarto preview        # dev server
quarto render         # full render into docs/ (gitignored, never commit)
tests/run_track1.sh   # run the GRASS assignment pages, see README.md
```

`tools/compare_text.py` compares the visible text of two rendered sites page
by page; it was used to check that the Quarto migration did not change any
wording.
