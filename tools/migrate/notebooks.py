#!/usr/bin/env python3
"""One-off copy of the GIS582-assignments notebooks into the topic folders.

    NOTEBOOKS_SRC=<export of GIS582-assignments> python3 tools/migrate/notebooks.py

Notebooks and their inputs/ are copied unchanged. Each folder README becomes
`assignments/notebooks.qmd` with the same text; the page lists the notebooks
as resources so they are published with the site.
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from manifest import TOPICS, topic_path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ["NOTEBOOKS_SRC"])
# Downloaded by 1B_Tutorial from its GitHub raw URL; too large for this repo.
SKIP = {"naip_2020.tif"}

for number, topic in TOPICS.items():
    source = SOURCE / topic["notebooks"]
    target = ROOT / topic_path(number, "assignments")
    target.mkdir(parents=True, exist_ok=True)
    notebooks = []
    for path in sorted(source.iterdir()):
        if path.name in SKIP or path.name == "README.md":
            continue
        if path.is_dir():
            shutil.copytree(path, target / path.name, dirs_exist_ok=True)
        else:
            shutil.copy2(path, target / path.name)
            if path.suffix == ".ipynb":
                notebooks.append(path.name)
    readme = (source / "README.md").read_text(encoding="utf-8")
    heading = re.match(r"# (.*)\n", readme)
    body = readme[heading.end() :].lstrip("\n")
    resources = notebooks + (["inputs/**"] if (source / "inputs").is_dir() else [])
    front = [
        "---",
        f"title: {json.dumps(heading.group(1), ensure_ascii=False)}",
        "resources:",
    ]
    front += [f"  - {json.dumps(item)}" for item in resources]
    front += ["---", "", ""]
    (target / "notebooks.qmd").write_text("\n".join(front) + body, encoding="utf-8")
    print(topic["dir"], len(notebooks), "notebooks")
