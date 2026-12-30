#!/usr/bin/env python3
"""One-off migration of the hand-written reveal.js decks to Quarto revealjs.

Run from the repository root, after html2qmd.py:

    LEGACY_ROOT=<export of main> python3 tools/migrate/slides2qmd.py

Each <section> becomes a slide. Slide text is carried over as is; layout
markup is translated to Quarto syntax (incremental lists, fragments, columns,
speaker notes) and images are converted to webp next to the topic they
belong to. Needs beautifulsoup4, html5lib and Pillow.
"""

import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup, Comment, NavigableString
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import html2qmd
from manifest import TOPICS, topic_path

ROOT = html2qmd.ROOT
SRC = html2qmd.SRC
LECTURES = SRC / "lectures"
MATH = "⟦M{}⟧"
MATH_RE = re.compile("⟦M(\\d+)⟧")
RASTER = {".png", ".jpg", ".jpeg", ".gif", ".tif", ".tiff"}
FOOTER = (
    "[Return Home]({home}) | GIS/MEA582: Geospatial Modeling and Analysis | "
    "&copy; 2008&ndash;2026 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | "
    "[NCSU GeoForAll Lab](https://geospatial.ncsu.edu/geoforall/), "
    "[Center for Geospatial Analytics](https://geospatial.ncsu.edu/)"
)

missing = []


def classes(tag):
    return tag.get("class") or []


def wrap(soup, tag, **attrs):
    div = soup.new_tag("div", **attrs)
    tag.wrap(div)
    return div


def stash_math(html):
    """Keep TeX away from the HTML parser and from Markdown escaping."""
    formulas = []

    def stash(match):
        formulas.append(match.group(0))
        return MATH.format(len(formulas) - 1)

    html = re.sub(r"\$\$.*?\$\$", stash, html, flags=re.DOTALL)
    html = re.sub(r"\\\[.*?\\\]", stash, html, flags=re.DOTALL)
    html = re.sub(r"\\\(.*?\\\)", stash, html, flags=re.DOTALL)
    return html, formulas


def restore_math(markdown, formulas):
    def restore(match):
        formula = formulas[int(match.group(1))]
        if formula.startswith("\\("):
            return "$" + formula[2:-2].strip() + "$"
        if formula.startswith("\\["):
            return "$$" + formula[2:-2] + "$$"
        return formula

    return MATH_RE.sub(restore, markdown)


def image_target(src, number, taken):
    """Return the new repo path for a lecture image, converting to webp."""
    rel = src.removeprefix("img/")
    stem, ext = posixpath.splitext(rel)
    new_ext = ".webp" if ext.lower() in RASTER else ext
    target = topic_path(number, "images", stem + new_ext)
    if taken.get(target, src) != src:
        target = topic_path(
            number, "images", f"{stem}_{ext.lower().lstrip('.')}{new_ext}"
        )
    taken[target] = src
    return target


def fragments_in_list(soup, lst):
    """Translate per-item fragments of one list into Quarto structures."""
    items = lst.find_all("li", recursive=False)
    flags = ["fragment" in classes(item) for item in items]
    for item in items:
        if "fragment" in classes(item):
            item["class"] = [c for c in classes(item) if c != "fragment"]
            if not item["class"]:
                del item["class"]
    if not any(flags):
        return
    if all(flags):
        wrap(soup, lst, **{"class": "incremental"})
        return
    first = flags.index(True)
    if all(flags[first:]):
        # Leading items shown at once, the rest one by one: two lists.
        tail = soup.new_tag(lst.name)
        for item in items[first:]:
            tail.append(item.extract())
        lst.insert_after(tail)
        wrap(soup, tail, **{"class": "incremental"})
        return
    for item, flag in zip(items, flags):
        if flag:
            span = soup.new_tag("span", **{"class": "fragment"})
            for child in list(item.contents):
                if getattr(child, "name", None) in ("ul", "ol"):
                    break
                span.append(child.extract())
            item.insert(0, span)


def transform_slide(soup, section, number, links, taken, jobs):
    """Rewrite one <section> in place and return its title element or None."""
    for tag in section.select("div.parent-page"):
        tag.decompose()
    for aside in section.find_all("aside"):
        aside.name = "div"
    title = None
    for child in section.find_all(["h1", "h2", "h3"]):
        if child.parent is section or child.parent.name == "p":
            title = child.extract()
            break
    for heading in section.find_all(["h1", "h2", "h3", "h4"]):
        heading.name = "h4" if heading.name == "h4" else "h3"

    for lst in section.find_all(["ul", "ol"]):
        if "fragment" in classes(lst):
            lst["class"] = [c for c in classes(lst) if c != "fragment"]
            wrap(soup, lst, **{"class": "fragment"})
        if "small" in classes(lst):
            lst["class"] = [c for c in classes(lst) if c != "small"]
            wrap(soup, lst, **{"class": "small"})
    for lst in section.find_all(["ul", "ol"]):
        fragments_in_list(soup, lst)

    for para in section.find_all("p"):
        kept = [
            c
            for c in classes(para)
            if c in ("fragment", "credit", "small", "title-foot")
        ]
        for attr in ("class", "style"):
            if attr in para.attrs:
                del para[attr]
        if kept and para.get_text(strip=True) + "".join(
            t.name for t in para.find_all()
        ):
            wrap(soup, para, **{"class": " ".join(kept)})
    for small in section.find_all("small"):
        small.name = "span"
        small["class"] = "small"
    for font in section.find_all("font"):
        font.name = "span"

    for img in section.find_all("img"):
        if "stretch" in classes(img):
            img["class"] = ["r-stretch" if c == "stretch" else c for c in classes(img)]
        if "style" in img.attrs:
            width = re.search(r"(?<![-\w])width:\s*([\d.]+%)", img["style"])
            if width:
                img["width"] = width.group(1)
            del img["style"]
        src = img.get("src", "")
        if re.match(r"^[a-z]+:", src):
            continue
        if not (LECTURES / src).exists():
            missing.append(src)
            continue
        target = image_target(src, number, taken)
        jobs[target] = src
        links[src] = posixpath.relpath(target, topic_path(number, "lectures"))
    for source in section.find_all(["source", "iframe"]):
        src = source.get("src", "")
        if (LECTURES / src).exists():
            target = image_target(src, number, taken)
            jobs[target] = src
            source["src"] = posixpath.relpath(target, topic_path(number, "lectures"))

    def column_width(tag):
        width = re.search(r"max-width:\s*([\d.]+%)", tag.get("style", ""))
        return width.group(1) if width else "47%"

    for left in section.find_all("div", class_="left"):
        group = [left]
        sibling = left.find_next_sibling()
        if sibling is not None and "right" in classes(sibling):
            if sibling.name != "div":
                # A floated image next to a text column gets its own column.
                width = column_width(sibling)
                sibling["class"] = [c for c in classes(sibling) if c != "right"]
                if not sibling["class"]:
                    del sibling["class"]
                sibling.attrs.pop("style", None)
                sibling = wrap(soup, sibling, style=f"max-width: {width}")
            group.append(sibling)
        columns = soup.new_tag("div", **{"class": "columns"})
        left.insert_before(columns)
        for column in group:
            column.attrs = {"class": "column", "width": column_width(column)}
            columns.append(column.extract())
    for right in section.find_all(class_="right"):
        if right.name == "div":
            right.attrs = {"class": "column", "width": column_width(right)}
            wrap(soup, right, **{"class": "columns"})
        else:
            right["class"] = [
                "float-right" if c == "right" else c for c in classes(right)
            ]
            right.attrs.pop("style", None)
    return title


def title_slide(section):
    """Read title, subtitle, author and institute from the first slide."""
    meta = {}
    heading = section.find("h2")
    if heading:
        meta["title"] = heading.extract()
    sub = section.find("h3")
    if sub:
        meta["subtitle"] = sub.extract()
    foot = section.select_one("p.title-foot")
    if foot:
        meta["institute"] = foot.extract()
    author = section.find("p")
    if author and author.get_text(strip=True):
        meta["author"] = author.extract()
    return meta


def to_markdown(html, links, comments, formulas):
    with tempfile.TemporaryDirectory() as tmp:
        links_file = Path(tmp) / "links.json"
        links_file.write_text(json.dumps(links), encoding="utf-8")
        env = dict(
            os.environ, MIG_LINKS=str(links_file), MIG_TAKE_TITLE="0", MIG_SLIDES="1"
        )
        result = subprocess.run(
            [
                "quarto",
                "pandoc",
                "-f",
                "html+raw_html",
                "-t",
                "markdown-smart-simple_tables-multiline_tables-grid_tables+pipe_tables",
                "--wrap=preserve",
                f"--lua-filter={html2qmd.LUA}",
            ],
            input=html,
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
    # Unbalanced or mistyped tags in the sources come through as raw HTML that
    # never did anything; drop them.
    markdown = re.sub(r'`</?(?:span|class="fragment")>`\{=html\}\s?', "", result.stdout)
    markdown = html2qmd.restore_comments(markdown, comments)
    return restore_math(markdown, formulas).strip()


def inline_markdown(tag, links, comments, formulas):
    if tag is None:
        return ""
    text = to_markdown(f"<p>{tag.decode_contents()}</p>", links, comments, formulas)
    return re.sub(r"\s*\n\s*", " ", text).strip()


def convert_deck(number, code, deck, pages, anchors):
    src = f"lectures/{deck}.html"
    dst = topic_path(number, "lectures", f"lecture_{code}.qmd")
    raw = (LECTURES / f"{deck}.html").read_text(encoding="utf-8")
    raw, formulas = stash_math(raw)
    soup = BeautifulSoup(f'<div id="deck">{raw}</div>', "html5lib")
    comments = []
    for node in soup.find_all(string=lambda s: isinstance(s, Comment)):
        comments.append(f"<!--{node}-->")
        node.replace_with(NavigableString(html2qmd.TOKEN.format(len(comments) - 1)))

    links, taken, jobs = {}, {}, {}
    root = soup.find(id="deck")
    for anchor in root.find_all("a", href=True):
        new = html2qmd.resolve(anchor["href"], src, dst, pages, anchors)
        if new:
            links[anchor["href"]] = new

    meta = {}
    chunks = []
    first = True
    for node in list(root.children):
        if isinstance(node, NavigableString):
            if node.strip():
                chunks.append(f"<p>{node}</p>")
            continue
        if node.name != "section":
            if "parent-page" not in classes(node):  # replaced by the footer link
                chunks.append(str(node))
            continue
        if first:
            first = False
            for tag in node.select("div.parent-page"):
                tag.decompose()
            meta = {
                key: inline_markdown(value, links, comments, formulas)
                for key, value in title_slide(node).items()
            }
            if not node.get_text(strip=True) and not node.find(
                ["img", "iframe", "video"]
            ):
                continue
        title = transform_slide(soup, node, number, links, taken, jobs)
        head = f"<h2>{title.decode_contents()}</h2>" if title is not None else "<hr>"
        chunks.append(head + node.decode_contents())

    body = to_markdown("\n".join(chunks), links, comments, formulas)
    parts = TOPICS[number]["parts"]
    letter = {"c": "b"}.get(code[-1], code[-1])
    part = next((p for p in parts if p[0] == letter), parts[0])
    front = {
        "title": meta.get("title", deck).replace("**", ""),
        "subtitle": meta.get("subtitle"),
        "author": meta.get("author"),
        "institute": meta.get("institute"),
    }
    lines = ["---"]
    for key, value in front.items():
        if value:
            lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
    lines += [
        "format:",
        "    revealjs:",
        "        theme: [simple, ../../../../theme.scss]",
        "        footer: "
        + json.dumps(FOOTER.format(home=f"../part_{part[0]}_{part[1]}.qmd")),
        "        slide-number: true",
        "aliases:",
        f"  - /lectures/{deck}.html",
        "---",
        "",
        "",
    ]
    target = ROOT / dst
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines) + body + "\n", encoding="utf-8")
    label = front["title"] + (f": {front['subtitle']}" if front["subtitle"] else "")
    return label, jobs


def convert_image(job):
    target, source = job
    target, source = Path(target), Path(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.suffix != ".webp":
        shutil.copy2(source, target)
        return None
    try:
        with Image.open(source) as image:
            if getattr(image, "is_animated", False):
                image.save(target, "WEBP", save_all=True, quality=80)
            else:
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert(
                        "RGBA"
                        if "A" in image.mode or "transparency" in image.info
                        else "RGB"
                    )
                image.save(target, "WEBP", quality=80)
    except Exception as error:  # noqa: BLE001 - report and keep going
        return f"{source}: {error}"
    return None


def main():
    pages, anchors, _ = html2qmd.build_maps()
    link_map = json.loads((ROOT / "tools/migrate/link_map.json").read_text())
    for key, value in link_map["anchors"].items():
        old, _, anchor = key.partition("#")
        anchors[(old, anchor)] = value
    all_jobs = {}
    labels = {}
    for number, topic in TOPICS.items():
        for code, deck in topic["lectures"]:
            label, jobs = convert_deck(number, code, deck, pages, anchors)
            labels[deck] = label
            all_jobs.update({str(ROOT / t): str(LECTURES / s) for t, s in jobs.items()})
            print(f"lecture_{code}: {deck} ({len(jobs)} images)")
        index = ROOT / topic_path(number, "index.qmd")
        text = index.read_text(encoding="utf-8")
        for code, deck in topic["lectures"]:
            text = text.replace(f"[LECTURE:{deck}]", f"[{labels[deck]}]")
        index.write_text(text, encoding="utf-8")
    todo = [(t, s) for t, s in sorted(all_jobs.items()) if not Path(t).exists()]
    with ProcessPoolExecutor() as pool:
        errors = [e for e in pool.map(convert_image, todo, chunksize=8) if e]
    print(f"{len(all_jobs)} images, {len(todo)} converted now")
    for error in errors:
        print("image error:", error)
    for src in sorted(set(missing)):
        print("missing image:", src)
    for src, href in sorted(set(html2qmd.unmapped)):
        print(f"unmapped link: {src}: {href}")


if __name__ == "__main__":
    main()
