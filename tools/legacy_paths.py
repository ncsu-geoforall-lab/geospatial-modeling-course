#!/usr/bin/env python3
"""Quarto post-render step: keep pre-Quarto file URLs working.

Pages get their old URL through `aliases:` in their frontmatter. Data files,
PDFs and report templates cannot carry an alias, and the course notebooks and
outside sites download them from the old locations, so they are copied there.
"""

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(os.environ.get("QUARTO_PROJECT_OUTPUT_DIR", ROOT / "docs"))
if not OUT.is_absolute():
    OUT = ROOT / OUT

COPIES = [
    ("course/topics/*/assignments/data/*", "grass/data"),
    ("course/data/*", "grass/data"),
    ("course/resources/*", "resources"),
]

for pattern, target in COPIES:
    for source in sorted(ROOT.glob(pattern)):
        if source.is_file() and source.suffix != ".qmd":
            destination = OUT / target / source.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
