#!/usr/bin/env python3
"""One-off migration of the legacy HTML fragments to Quarto .qmd files.

Run from the repository root:

    python3 tools/migrate/html2qmd.py

Text is transferred as is. The script only changes markup: headings, lists,
code blocks and links become Markdown, HTML comments are carried over, and
internal links are pointed at the new file locations.
"""

import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from manifest import (
    EXTRA_ALIASES,
    GENERATED,
    PAGES,
    SOFTWARE,
    STATIC_DIRS,
    STATIC_FILES,
    TERM_URLS,
    TOPICS,
    topic_path,
)

ROOT = Path(__file__).resolve().parents[2]
# Where the legacy sources are read from (a checkout or export of `main`).
SRC = Path(os.environ.get("LEGACY_ROOT", ROOT))
LUA = Path(__file__).with_name("html2qmd.lua")
TOKEN = "⟦C{}⟧"
TOKEN_RE = re.compile("⟦C(\\d+)⟧")
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
SOFTWARE_LABEL = {"grass": "GRASS", "arcpro": "ArcGIS Pro", "arcgis": "ArcGIS"}

unmapped = []


# ---------------------------------------------------------------- link map


def build_maps():
    """Return ({old path: new path}, {(old path, anchor): new path})."""
    pages = dict(PAGES)
    pages.update(GENERATED)
    anchors = {}
    for number, topic in TOPICS.items():
        pages[topic["src"]] = topic_path(number, "index.qmd")
        for letter, slug, _ in topic["parts"]:
            part = topic_path(number, f"part_{letter}_{slug}.qmd")
            if len(topic["parts"]) == 1:
                pages[topic["src"]] = part
        for code, deck in topic["lectures"]:
            pages[f"lectures/{deck}.html"] = topic_path(
                number, "lectures", f"lecture_{code}.qmd"
            )
        for software in SOFTWARE:
            for slug in topic["pages"]:
                if (SRC / software / f"{slug}.html").exists():
                    name = slug if slug.startswith(software) else f"{software}_{slug}"
                    pages[f"{software}/{slug}.html"] = topic_path(
                        number, "assignments", f"{name}.qmd"
                    )
    for src in sorted((SRC / "project_titles").glob("*.html")):
        pages[f"project_titles/{src.name}"] = f"course/project_titles/{src.stem}.qmd"

    files = dict(STATIC_FILES)
    for old_dir, new_dir in STATIC_DIRS.items():
        for path in sorted((SRC / old_dir).rglob("*")):
            if path.is_file():
                rel = path.relative_to(SRC / old_dir).as_posix()
                files[f"{old_dir}/{rel}"] = f"{new_dir}/{rel}"
    for path in sorted((SRC / "resources").iterdir()):
        if path.is_file() and path.suffix != ".html":
            files[f"resources/{path.name}"] = f"course/resources/{path.name}"
    for path in sorted((SRC / "grass" / "data").iterdir()):
        files[f"grass/data/{path.name}"] = data_target(path.name)
    pages.update(files)
    return pages, anchors, files


def data_target(name):
    """Put a data file in the topic of the first GRASS page that links it."""
    for number, topic in TOPICS.items():
        for slug in topic["pages"]:
            page = SRC / "grass" / f"{slug}.html"
            if page.exists() and f"data/{name}" in page.read_text(encoding="utf-8"):
                return topic_path(number, "assignments", "data", name)
    return f"course/data/{name}"


def resolve(href, src, dst, pages, anchors):
    """Translate one legacy href/src written in `src` for the page at `dst`."""
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href) or href.startswith(("#", "//")):
        return None
    path, _, fragment = href.partition("#")
    if not path:
        return None
    old = posixpath.normpath(posixpath.join(posixpath.dirname(src), path))
    new = anchors.get((old, fragment)) or pages.get(old)
    if new is None:
        unmapped.append((src, href))
        return None
    rel = posixpath.relpath(new, posixpath.dirname(dst) or ".")
    return rel + (f"#{fragment}" if fragment else "")


# ------------------------------------------------------------- conversion


def preprocess(html):
    """Protect what pandoc's HTML reader would drop or flatten."""
    comments = []

    def stash(match):
        comments.append(match.group(0))
        return TOKEN.format(len(comments) - 1)

    html = html.replace("<h2<h2>", "<h2>")  # typo in arcpro/terrain_analysis.html
    # An id cannot contain a space in Markdown (projects.html has one).
    html = re.sub(
        r'id="([^"]* [^"]*)"',
        lambda m: 'id="' + m.group(1).replace(" ", "_") + '"',
        html,
    )
    html = COMMENT_RE.sub(stash, html)
    # A comment sitting between list items would become an empty bullet;
    # carry it into the item that follows instead.
    moved = True
    while moved:
        html, count = re.subn(
            "(\u27e6C\\d+\u27e7)(\\s*)(<(?:li|dt|dd)\\b[^>]*>)", r"\3\1\2", html
        )
        moved = count > 0
    html = re.sub(
        r'<em\s+class="module">(.*?)</em>',
        r'<span class="module">\1</span>',
        html,
        flags=re.DOTALL,
    )
    html = re.sub(r"<pre>\s*<code>", '<pre class="bash"><code>', html)
    html = re.sub(
        r'<pre data-run="no">\s*<code>', '<pre class="bash" data-run="no"><code>', html
    )
    # `filename` is a Quarto code block option that prints a label; keep the
    # name under another key so the page text does not change.
    html = re.sub(r"<pre data-filename=", '<pre class="text" data-file=', html)
    html = re.sub(r"<pre>", '<pre class="text">', html)
    # Browsers drop a newline right after <pre>; pandoc keeps one after <code>.
    html = re.sub(r"(<pre[^>]*>(?:<code[^>]*>)?)\n", r"\1", html)
    html = re.sub(r'<dl class="qa">', '<div class="qa"><dl>', html)
    if '<div class="qa"><dl>' in html:
        html = html.replace("</dl>", "</dl></div>")
    return html, comments


def restore_comments(markdown, comments):
    """Put the stashed HTML comments back where their tokens ended up.

    A comment inside a code block cannot stay there (it would be shown as
    code), so it is placed directly above the block.
    """
    lines = []
    fence_at = None
    for line in markdown.split("\n"):
        is_fence = re.match(r"\s*(```|~~~)", line)
        if is_fence:
            fence_at = len(lines) if fence_at is None else None
            if fence_at is None:
                lines.append(line)
                continue
        if not TOKEN_RE.search(line):
            lines.append(line)
            continue
        indent = re.match(r"\s*", line).group(0)
        if fence_at is not None and not is_fence:
            fence_indent = re.match(r"\s*", lines[fence_at]).group(0)
            moved = []
            for number in TOKEN_RE.findall(line):
                body = comments[int(number)].split("\n")
                moved += [fence_indent + part.strip() for part in body if part.strip()]
                moved.append("")
            lines[fence_at:fence_at] = moved
            fence_at += len(moved)
            rest = TOKEN_RE.sub("", line)
            if rest.strip():
                lines.append(rest)
            continue
        whole = TOKEN_RE.fullmatch(line.strip())
        if whole:
            body = comments[int(whole.group(1))].split("\n")
            lines.append(indent + body[0])
            lines.extend(indent + part if part.strip() else "" for part in body[1:])
            continue

        def inline(match, indent=indent):
            body = [p for p in comments[int(match.group(1))].split("\n") if p.strip()]
            return ("\n" + indent).join(body)

        lines.append(TOKEN_RE.sub(inline, line))
    return "\n".join(lines)


def convert(html, src, dst, pages, anchors, title_from_heading=True):
    """Convert an HTML fragment. Returns (title, markdown body)."""
    html, comments = preprocess(html)
    links = {}
    for attr_value in set(re.findall(r'(?:href|src)\s*=\s*"([^"]*)"', html)):
        new = resolve(attr_value, src, dst, pages, anchors)
        if new:
            links[attr_value] = new
    with tempfile.TemporaryDirectory() as tmp:
        links_file = Path(tmp) / "links.json"
        title_file = Path(tmp) / "title.txt"
        links_file.write_text(json.dumps(links), encoding="utf-8")
        env = dict(
            os.environ,
            MIG_LINKS=str(links_file),
            MIG_TITLE=str(title_file),
            MIG_TAKE_TITLE="1" if title_from_heading else "0",
        )
        result = subprocess.run(
            [
                "quarto",
                "pandoc",
                "-f",
                "html",
                "-t",
                "markdown-smart-simple_tables-multiline_tables-grid_tables+pipe_tables",
                "--wrap=preserve",
                f"--lua-filter={LUA}",
            ],
            input=html,
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        title = title_file.read_text(encoding="utf-8") if title_file.exists() else ""
    markdown = result.stdout
    for url, shortcode in TERM_URLS.items():
        markdown = markdown.replace(f"]({url})", f"]({shortcode})")
    return title.strip(), restore_comments(markdown, comments).rstrip() + "\n"


def yaml_value(value):
    if isinstance(value, list):
        return "\n" + "\n".join(f"  - {yaml_value(item)}" for item in value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def write_page(dst, meta, body):
    target = ROOT / dst
    target.parent.mkdir(parents=True, exist_ok=True)
    front = "\n".join(f"{key}: {yaml_value(value)}" for key, value in meta.items())
    target.write_text(f"---\n{front}\n---\n\n{body}", encoding="utf-8")


def alias_for(src):
    return ["/" + src] + EXTRA_ALIASES.get(src, [])


# ------------------------------------------------------------------ pages


def convert_plain(src, dst, pages, anchors, extra=None):
    html = (SRC / src).read_text(encoding="utf-8")
    title, body = convert(html, src, dst, pages, anchors)
    meta = {"title": title}
    meta.update(extra or {})
    meta["aliases"] = alias_for(src)
    write_page(dst, meta, body)
    return title


def split_topic(html):
    """Split a topic page into (title, [(id, title, html)], homework html)."""
    protected, comments = [], []

    def stash(match):
        comments.append(match.group(0))
        return f"⟦K{len(comments) - 1}⟧"

    text = COMMENT_RE.sub(stash, html)

    def unstash(chunk):
        return re.sub("⟦K(\\d+)⟧", lambda m: comments[int(m.group(1))], chunk)

    title_match = re.search(r"<h2[^>]*>(.*?)</h2>", text, re.DOTALL)
    homework = re.search(r"<h3>\s*(Homework|Assignment:)", text)
    head = text[title_match.end() : homework.start()]
    tail = text[homework.start() :]
    starts = list(re.finditer(r'<h3 id="([^"]+)" class="subtopic">(.*?)</h3>', head))
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(head)
        protected.append((match.group(1), match.group(2), head[match.end() : end]))
    intro = head[: starts[0].start()] if starts else head
    return (
        title_match.group(0),
        unstash(intro),
        [(a, t, unstash(b)) for a, t, b in protected],
        unstash(tail),
    )


def convert_topics(pages, anchors):
    """Register anchors, then write index, part and assignment pages."""
    plans = {}
    for number, topic in TOPICS.items():
        html = (SRC / topic["src"]).read_text(encoding="utf-8")
        title_html, intro, sections, homework = split_topic(html)
        parts = topic["parts"]
        if len(parts) > 1:
            assert len(sections) == len(parts), topic["src"]
            for (letter, slug, _), (anchor, _, _) in zip(parts, sections):
                anchors[(topic["src"], anchor)] = topic_path(
                    number, f"part_{letter}_{slug}.qmd"
                )
        plans[number] = (title_html, intro, sections, homework)

    info = {}
    for number, topic in TOPICS.items():
        title_html, intro, sections, homework = plans[number]
        src = topic["src"]
        parts = topic["parts"]
        written = []
        if len(parts) == 1:
            letter, slug, date = parts[0]
            dst = topic_path(number, f"part_{letter}_{slug}.qmd")
            body_html = title_html + intro
            for anchor, heading, section in sections:
                body_html += f'<h3 id="{anchor}">{heading}</h3>' + section
            title, body = convert(body_html, src, dst, pages, anchors)
            meta = {
                "topic": f"Topic {number}: {topic['name']}",
                "title": title,
                "date": date,
                "activity": "Lecture & Lab",
                "assignment-due-date": topic["due"],
                "aliases": alias_for(src),
            }
            write_page(dst, meta, body)
            written.append((dst, title))
            topic_title = title
        else:
            topic_title, _ = convert(title_html, src, src, pages, anchors)
            for (letter, slug, date), (anchor, heading, section) in zip(
                parts, sections
            ):
                dst = topic_path(number, f"part_{letter}_{slug}.qmd")
                body_html = f"<h2>{heading}</h2>" + section
                title, body = convert(body_html, src, dst, pages, anchors)
                meta = {
                    "topic": f"Topic {number}{letter.upper()}: {topic['name']}",
                    "title": title,
                    "date": date,
                    "activity": "Lecture & Lab",
                    "assignment-due-date": topic["due"],
                }
                write_page(dst, meta, body)
                written.append((dst, title))

        hw_dst = topic_path(number, "assignments", f"assignment_{number}.qmd")
        hw_html = re.sub(
            r"<h3>(.*?)</h3>", r"<h2>\1</h2>", homework, count=1, flags=re.DOTALL
        )
        hw_title, hw_body = convert(hw_html, src, hw_dst, pages, anchors)
        write_page(
            hw_dst,
            {
                "topic": f"Topic {number}: {topic['name']}",
                "title": hw_title,
                "date": topic["due"],
                "activity": "Assignment Due",
                "assignment-due-date": topic["due"],
            },
            hw_body,
        )
        info[number] = {
            "title": topic_title,
            "intro": intro if len(parts) > 1 else "",
            "parts": written,
            "homework": (hw_dst, hw_title),
            "assignments": [],
        }
    return info


def convert_assignment_pages(pages, anchors, info):
    for software in SOFTWARE:
        for number, topic in TOPICS.items():
            for slug in topic["pages"]:
                src = f"{software}/{slug}.html"
                if src not in pages:
                    continue
                dst = pages[src]
                title = convert_plain(src, dst, pages, anchors)
                info[number]["assignments"].append((software, dst, title))


def write_topic_indexes(info, pages, anchors):
    for number, topic in TOPICS.items():
        data = info[number]
        base = topic_path(number)
        lines = []
        if data["intro"].strip():
            _, intro_md = convert(
                data["intro"], topic["src"], f"{base}/index.qmd", pages, anchors, False
            )
            if intro_md.strip():
                lines += [intro_md.rstrip(), ""]
        lines += ["## Content", ""]
        for dst, title in data["parts"]:
            lines.append(f"- [{title}]({posixpath.relpath(dst, base)})")
        lines += ["", "## Slides", ""]
        for code, deck in topic["lectures"]:
            lines.append(f"- [LECTURE:{deck}](lectures/lecture_{code}.qmd)")
        lines += ["", "## Assignments", ""]
        hw_dst, hw_title = data["homework"]
        lines.append(f"- [{hw_title}]({posixpath.relpath(hw_dst, base)})")
        for software in SOFTWARE:
            for name, dst, title in data["assignments"]:
                if name == software:
                    lines.append(
                        f"  - [{SOFTWARE_LABEL[software]}: {title}]"
                        f"({posixpath.relpath(dst, base)})"
                    )
        notebook_page = ROOT / base / "assignments" / "notebooks.qmd"
        if notebook_page.exists():
            match = re.search(
                r'^title: (".*")$', notebook_page.read_text(), re.MULTILINE
            )
            lines.append(
                f"  - [Jupyter Notebook: {json.loads(match.group(1))}](assignments/notebooks.qmd)"
            )
            for notebook in sorted((ROOT / base / "assignments").glob("*.ipynb")):
                lines.append(f"    - [{notebook.name}](assignments/{notebook.name})")
        meta = {
            "title": data["title"],
            "description": "; ".join(title for _, title in data["parts"])
            if len(data["parts"]) > 1
            else "",
            "order": number,
        }
        if len(topic["parts"]) > 1:
            meta["aliases"] = alias_for(topic["src"])
        if not meta["description"]:
            del meta["description"]
        write_page(f"{base}/index.qmd", meta, "\n".join(lines) + "\n")


def copy_static(files):
    for old, new in files.items():
        target = ROOT / new
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(SRC / old, target)


def main():
    pages, anchors, files = build_maps()
    info = convert_topics(pages, anchors)
    convert_assignment_pages(pages, anchors, info)
    write_topic_indexes(info, pages, anchors)
    for src, dst in PAGES.items():
        convert_plain(src, dst, pages, anchors)
    for src_path in sorted((SRC / "project_titles").glob("*.html")):
        src = f"project_titles/{src_path.name}"
        convert_plain(src, pages[src], pages, anchors)
    copy_static(files)
    (ROOT / "tools/migrate/link_map.json").write_text(
        json.dumps(
            {
                "pages": pages,
                "anchors": {f"{k[0]}#{k[1]}": v for k, v in anchors.items()},
            },
            indent=1,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    if unmapped:
        print("Links that point at nothing in the legacy tree (left unchanged):")
        for src, href in sorted(set(unmapped)):
            print(f"  {src}: {href}")


if __name__ == "__main__":
    main()
