#!/usr/bin/env python3
"""Turn the command examples of a GRASS assignment page into a test script.

    python3 tests/qmd2tests.py course/topics/<topic>/assignments/grass_<page>.qmd > test.sh

Every ```bash block of the page is runnable documentation. The generated
script runs the commands one by one in a GRASS session, keeps going after a
failure, and records PASS/FAIL/SKIP for each command in results.tsv together
with its output in commands.log. Successor of the pre-Quarto doc2tests.py.

Rules:
- blocks marked {.bash run="no"} are not run
- {.text file="name.txt"} blocks are written to that file first
- `d.out.file name` (a GUI command) becomes a copy of the rendered image
- `cd`, comments, and tools that need files the course does not ship are skipped
"""

import re
import sys

FENCE = re.compile(r"^\s*```+\s*(.*)$")
SKIP = [
    (re.compile(r"^cd(\s|$)"), "changes the working directory"),
    (re.compile(r"^#"), "comment"),
    (re.compile(r"^(lasinfo|las2las|pdal)\s"), "needs external tool and data"),
    (re.compile(r"^g\.gui"), "opens the GUI"),
]
PYTHON = re.compile(r"^(import |from |gs\.|for .* in .*:)")

HEADER = r"""#!/usr/bin/env bash
# Test script generated from documentation by tests/qmd2tests.py

RESULTS=${RESULTS:-results.tsv}
LOG=${LOG:-commands.log}
: > "$RESULTS"
: > "$LOG"
export GRASS_OVERWRITE=1

run() {
    local line=$1 status command
    command=$(cat)
    printf '\n### line %s\n%s\n' "$line" "$command" >> "$LOG"
    if eval "$command" >> "$LOG" 2>&1; then status=PASS; else status=FAIL; fi
    printf '%s\t%s\t%s\n' "$status" "$line" "$(printf '%s' "$command" | head -1)" >> "$RESULTS"
}

skip() {
    printf 'SKIP\t%s\t%s\t(%s)\n' "$1" "$2" "$3" >> "$RESULTS"
}

# render d.* commands to a file, as the GUI map display would
d.mon start=cairo output=map.png >> "$LOG" 2>&1
"""

FOOTER = r"""
d.mon stop=cairo >> "$LOG" 2>&1
"""


def blocks(lines):
    """Yield (first line number, attributes, [lines]) for each fenced block."""
    inside = None
    for number, line in enumerate(lines, 1):
        fence = FENCE.match(line)
        if inside is None:
            if fence and fence.group(1):
                inside = (number + 1, fence.group(1), [])
        elif fence and not fence.group(1):
            yield inside
            inside = None
        else:
            inside[2].append(line.rstrip("\n"))


def commands(start, body):
    """Join continuation lines; yield (line number, command)."""
    current, first = [], start
    for offset, line in enumerate(body):
        if not current:
            first = start + offset
        current.append(line)
        joined = "\n".join(current)
        if line.rstrip().endswith("\\") or joined.count('"') % 2:
            continue
        if joined.strip():
            yield first, joined
        current = []
    if current and "\n".join(current).strip():
        yield first, "\n".join(current)


def emit(number, command):
    return f"run {number} <<'GENERATED_EOF'\n{command}\nGENERATED_EOF"


def classify(page, results, known):
    """Rewrite FAIL to XFAIL in results.tsv for commands listed as known failures."""
    rules = []
    with open(known, encoding="utf-8") as source:
        for line in source:
            if line.strip() and not line.startswith("#"):
                name, pattern, reason = line.rstrip("\n").split("\t")
                if name == page:
                    rules.append((re.compile(pattern), reason))
    with open(results, encoding="utf-8") as source:
        rows = source.read().splitlines()
    for index, row in enumerate(rows):
        fields = row.split("\t")
        if fields[0] == "FAIL":
            reason = next((why for rule, why in rules if rule.search(fields[2])), None)
            if reason:
                rows[index] = "\t".join(["XFAIL", *fields[1:], f"({reason})"])
    with open(results, "w", encoding="utf-8") as target:
        target.write("\n".join(rows) + "\n")


def main():
    if sys.argv[1] == "--classify":
        classify(*sys.argv[2:5])
        return
    with open(sys.argv[1], encoding="utf-8") as source:
        lines = source.readlines()
    out = [HEADER]
    for start, attributes, body in blocks(lines):
        file_name = re.search(r'file="([^"]+)"', attributes)
        if file_name:
            text = "\n".join(body)
            out.append(
                f"cat > '{file_name.group(1)}' <<'GENERATED_EOF'\n{text}\nGENERATED_EOF"
            )
            continue
        if "bash" not in attributes or 'run="no"' in attributes:
            continue
        if any(PYTHON.match(line) for line in body):
            code = "\n".join(body)
            out.append(emit(start, f"python3 - <<'PYTHON_EOF'\n{code}\nPYTHON_EOF"))
            continue
        for number, command in commands(start, body):
            stripped = command.strip()
            reason = next((why for rule, why in SKIP if rule.match(stripped)), None)
            if reason:
                first = stripped.splitlines()[0]
                out.append(
                    f"skip {number} {first!r} {reason!r}".replace("\\'", "'\"'\"'")
                )
                continue
            saved = re.match(
                r"^d\.out\.file\s+(?:output=)?(\S+?)(\.png)?(\s.*)?$", stripped
            )
            if saved:
                command = f"cp map.png {saved.group(1)}.png"
            out.append(emit(number, command))
    out.append(FOOTER)
    sys.stdout.write("\n".join(out))


if __name__ == "__main__":
    main()
