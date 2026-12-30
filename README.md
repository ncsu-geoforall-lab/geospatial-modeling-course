NCSU GIS/MEA582: Geospatial Modeling and Analysis
=================================================

[![Quarto Publish](https://github.com/ncsu-geoforall-lab/geospatial-modeling-course/actions/workflows/publish.yml/badge.svg)](https://github.com/ncsu-geoforall-lab/geospatial-modeling-course/actions/workflows/publish.yml)

Authors
-------

Copyright 2008-2024 by

 * Helena Mitasova
 * Rob Austin
 * Anna Petrasova
 * Vaclav Petras
 * Paul Paris
 * Corey White

Course developed at North Carolina State University,
Center for Geospatial Analytics and
Department of Marine, Earth, and Atmospheric Sciences.

See the license below.

Online version of the materials
-------------------------------

The (static) website for this course is using GitHub pages and the URL is:

* https://ncsu-geoforall-lab.github.io/geospatial-modeling-course

Old URLs (for archival purposes):

    https://ncsu-osgeorel.github.io/geospatial-modeling-course
    https://courses.ncsu.edu/gis582/common
    https://courses.ncsu.edu/mea582/common/GIST.html


Basic Git introduction
----------------------

Clone this repository using `git clone` and the URL from the green button
near the top of the page (this is a Git alternative to downloading a ZIP file).

Change directory (using `cd`) into the newly created directory.

Once you edit some files, use `git commit` to commit them. Use `-a` flag to
commit all or specify the filenames to commit just some of them.
Use `-m "some commit message"` to describe the changes you made.
The fastest way to commit might be, for example:

    git commit -am "updated for GRASS 8.4.2"

If you want to provide a longer commit message, just omit the `-m "..."` and
you will get an editor (`nano` by default) where you can write a commit message.

If you created a new file, you have to tell Git to start tracking it:

    git add some_file.txt

If you want to delete or move files, use `git rm` and `git mv`.

To see what files where changed, added or deleted use `git status`.

To review the changes in the files use `git diff`.

The commit itself records the change locally but does not put the change
to the remote repository.
Once you are ready to share your changes with others use `git push`
to put the changes to the remote repository.
All commits which were not pushed yet will by pushed.

To get the changes of other contributors use `git pull`.
You always have to pull before you push. It is often necessary to commit
your changes before `git pull` otherwise Git will not be able to merge
the incoming changes. If you get an editor with a message about merging,
it is enough just to use the generated message by exiting the editor
(using Ctrl+X in case the editor is `nano`).
If the automatic merge is not possible, Git will put the conflicting parts
into the files and mark them. Consult the further steps with other contributors.


Build and publish
-----------------

The website is a [Quarto](https://quarto.org/) project. Install Quarto
(1.10 or newer) and the Python requirements, then preview or render:

    uv venv && uv pip install -r requirements.txt   # once
    source .venv/bin/activate
    quarto preview        # development server with live reload
    quarto render         # full render into docs/

`docs/` is ignored by Git and is never committed. A ready-made environment
with GRASS and Quarto is in `.devcontainer/` (see its README).

Once changes are pushed to the main branch, the website is rendered and
deployed to the `gh-pages` branch automatically by GitHub Actions
(`.github/workflows/publish.yml`). Pull requests are rendered and their
internal links checked by `.github/workflows/pr-check.yml`.

File naming and page frontmatter drive the schedule, the sidebar and the
topics index. See [CONTRIBUTING.md](CONTRIBUTING.md) before adding or moving
pages.


New semester checklist
----------------------

A list of what should be changed, updated or checked for new semester
in the web pages.

* update `_variables.yml`: term, Class Search syllabus link, Moodle link
  (the Moodle link is repeated in the page footer in `_quarto.yml`)
* upload the official syllabus using the
  [syllabus tool](https://sis.emas.ncsu.edu/faculty/online-syllabi/) in MyPack
  Portal (the Class Search snapshot URL is term-specific)
* change dates in the schedule: `date` and `assignment-due-date` in
  `course/topics/*/part_*.qmd` and `course/topics/*/assignments/assignment_*.qmd`,
  and the rows in `course/content/special_dates.yml`
* create a new page for project titles in `course/project_titles/` and link it
* search for all other occurrences of string `term-changes` and update
* update to current GRASS release
* email students with link to the website and to Moodle

The `term-changes` should be added to all places which needs to be
changed each semester (term). In Markdown it is added as a class, for
example `[Moodle](...){.term-changes}`.
All occurrences can be found using:

```
grep -IrnE term-changes --exclude=README.md --exclude-dir={docs,.git,.quarto}
```

### New calendar year changes

Change the copyright years in this readme, in the page footer in
`_quarto.yml` and in the `footer:` of the lecture decks
(`course/topics/*/lectures/*.qmd`).
Confirm with:

```
grep -Irn "[^0-9]old_year_here[^0-9]" --exclude-dir={docs,.git,.quarto}
```

### Updating for new GRASS releases

GRASS tools are written as `[r.mapcalc]{.module}` and linked to the manual
by `filters/grass-module.lua`. The manual base URL is `grass-manual-url` in
`_quarto.yml`; the version shown to students is `software.grass.version` in
`_variables.yml`. The test workflow and the devcontainer pin a GRASS Docker
image (`.github/workflows/test-assignments.yml`, `.devcontainer/Dockerfile`).

Find other locations where a specific GRASS version is
mentioned (replace `X` and `Y` with version number):

```
grep -IrnE "[^0-9]X\.Y[^0-9]" --exclude=README.md --exclude-dir={docs,.git,.quarto}
```

Testing GRASS assignments
-----------------------------

Command examples in the GRASS assignment pages are fenced `bash` code
blocks. They are machine-readable: `tests/qmd2tests.py` turns a page into a
script, and `tests/run_track1.sh` runs every page in a fresh mapset of the
`nc_spm_08_grass7` sample dataset (expected in `~/grassdata`, or set
`GRASSDATA`):

```
tests/run_track1.sh                # all pages
tests/run_track1.sh map_algebra    # one page
```

Exported maps, `results.tsv` (PASS/FAIL per command) and `commands.log` are
written to `tests/output/track1/<page>/`. Commands that cannot work in an
automated run are listed with the reason in `tests/known_failures.tsv`.

The notebooks are executed with:

```
pip install -r tests/requirements.txt
python tests/run_notebooks.py              # all tutorials and assignments
python tests/run_notebooks.py 3A_Tutorial  # one notebook
```

Both run weekly and on pull requests that touch assignments
(`.github/workflows/test-assignments.yml`).


License
-------

The text and images in this repository are under CC BY-SA 4.0 license.

Note that a lot of things are just linked material or data from different
sources which can have different licenses.

The license does not apply to logos included in the web pages.
