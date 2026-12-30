#!/usr/bin/env python3
"""Print the per-topic sidebar tree for _quarto.yml from the migrated files."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from manifest import SOFTWARE, TOPICS, topic_path

ROOT = Path(__file__).resolve().parents[2]
LABEL = {"grass": "GRASS", "arcpro": "ArcGIS Pro", "arcgis": "ArcGIS"}


def title_of(path):
    text = (ROOT / path).read_text(encoding="utf-8")
    match = re.search(r'^title: (".*")$', text, re.MULTILINE)
    return json.loads(match.group(1)) if match else path


def item(text, href, indent):
    pad = " " * indent
    return f"{pad}- text: {json.dumps(text)}\n{pad}  href: {href}"


out = []
for number, topic in TOPICS.items():
    base = topic_path(number)
    out.append(f"        - section: {json.dumps(title_of(base + '/index.qmd'))}")
    out.append(f"          href: {base}/index.qmd")
    out.append("          contents:")
    for letter, slug, _ in topic["parts"]:
        path = f"{base}/part_{letter}_{slug}.qmd"
        out.append(item(title_of(path), path, 12))
    out.append("            - section: Slides\n              contents:")
    for code, _ in topic["lectures"]:
        path = f"{base}/lectures/lecture_{code}.qmd"
        if (ROOT / path).exists():
            out.append(item(f"Lecture {code.upper()}", path, 16))
    out.append("            - section: Assignments\n              contents:")
    path = f"{base}/assignments/assignment_{number}.qmd"
    out.append(item(title_of(path), path, 16))
    for software in SOFTWARE:
        pages = []
        for slug in topic["pages"]:
            name = slug if slug.startswith(software) else f"{software}_{slug}"
            path = f"{base}/assignments/{name}.qmd"
            if (ROOT / path).exists():
                pages.append(item(title_of(path), path, 20))
        if pages:
            out.append(
                f"                - section: {LABEL[software]}\n                  contents:"
            )
            out.extend(pages)
    path = f"{base}/assignments/notebooks.qmd"
    if (ROOT / path).exists():
        out.append(item("Jupyter Notebooks", path, 16))
print("\n".join(out))
