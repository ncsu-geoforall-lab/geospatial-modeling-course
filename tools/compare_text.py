#!/usr/bin/env python3
"""Check that the Quarto site carries the same text as the legacy site.

    python3 tools/compare_text.py <legacy build dir> [docs]

For every legacy page, the visible text of its <main> element is compared,
word by word, with the text of the page (or pages) that replaced it. Markup,
whitespace and navigation chrome are ignored; any other difference is printed.
Needs tools/migrate/link_map.json and beautifulsoup4.
"""

import difflib
import json
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent / "migrate"))
from manifest import GENERATED, TOPICS, topic_path

ROOT = Path(__file__).resolve().parent.parent
SKIP_NEW = [
    "nav",
    "#TOC",
    ".quarto-title-meta",
    ".quarto-title-breadcrumbs",
    ".quarto-categories",
    ".listing-description",
    "script",
    "style",
    ".sidebar",
]


def words(node):
    # Syntax highlighting splits code into spans; read code blocks as one string.
    for pre in node.find_all("pre"):
        pre.string = pre.get_text("")
    return re.sub(r"\s+", " ", node.get_text(" ")).split()


def old_words(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    main = soup.find("main") or soup.body
    for tag in main.find_all(["script", "style"]):
        tag.decompose()
    return words(main)


def new_words(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    main = soup.select_one("main#quarto-document-content") or soup.find("main")
    for selector in SKIP_NEW:
        for tag in main.select(selector):
            tag.decompose()
    return words(main)


MATH_DELIMITERS = re.compile(r"\$\$|\\\[|\\\]|\\\(|\\\)")


def slide_words(path, skip):
    """Text of a reveal.js deck, without footers and math delimiters."""
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    slides = soup.select_one("div.slides")
    for selector in skip:
        for tag in slides.select(selector):
            tag.decompose()
    for pre in slides.find_all("pre"):
        pre.string = pre.get_text("")
    text = MATH_DELIMITERS.sub(" ", slides.get_text(" "))
    return re.sub(r"\s+", " ", text).split()


def html_path(docs, qmd):
    return docs / (qmd[: -len(".qmd")] + ".html")


def main():
    legacy = Path(sys.argv[1])
    docs = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs"
    link_map = json.loads((ROOT / "tools/migrate/link_map.json").read_text())
    targets = {}
    for old, new in link_map["pages"].items():
        if old.endswith(".html") and old not in GENERATED:
            targets[old] = [new]
    for number, topic in TOPICS.items():
        parts = [
            topic_path(number, f"part_{letter}_{slug}.qmd")
            for letter, slug, _ in topic["parts"]
        ]
        head = [topic_path(number, "index.qmd")] if len(parts) > 1 else []
        targets[topic["src"]] = (
            head
            + parts
            + [topic_path(number, "assignments", f"assignment_{number}.qmd")]
        )

    failures = 0
    checked = 0
    for old, new_pages in sorted(targets.items()):
        old_file = legacy / old
        if not old_file.exists():
            continue
        if old.startswith("lectures/"):
            before = slide_words(old_file, [".parent-page", "script", "style"])
            after = slide_words(
                html_path(docs, new_pages[0]),
                [
                    ".footer",
                    ".slide-number",
                    "script",
                    "style",
                    ".quarto-auto-generated-content",
                ],
            )
            new_pages = new_pages[:1]
        else:
            before = old_words(old_file)
            after = []
        for index, page in enumerate(
            new_pages if not old.startswith("lectures/") else []
        ):
            page_words = new_words(html_path(docs, page))
            if index == 0 and len(new_pages) > 1 and page.endswith("index.qmd"):
                # A topic landing page contributes its title only; the rest
                # is generated navigation.
                soup = BeautifulSoup(
                    html_path(docs, page).read_text(encoding="utf-8"), "html.parser"
                )
                page_words = words(soup.select_one("h1.title"))
            after += page_words
        checked += 1
        if before == after:
            continue
        failures += 1
        print(f"\n=== {old} -> {', '.join(new_pages)}")
        matcher = difflib.SequenceMatcher(None, before, after, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            context = " ".join(before[max(0, i1 - 4) : i1])
            print(f"  [{tag}] ...{context} | old: {' '.join(before[i1:i2])!r}")
            print(f"  {' ' * len(tag)}      new: {' '.join(after[j1:j2])!r}")
    print(f"\n{checked} pages compared, {failures} with differences")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
