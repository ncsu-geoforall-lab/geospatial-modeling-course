#!/usr/bin/env python3
"""Execute the assignment notebooks (Track 2) and report cell failures.

    python3 tests/run_notebooks.py [name ...]     e.g. 3A_Tutorial 4B_Tutorial

Needs GRASS on PATH, the packages in tests/requirements.txt, and the sample
datasets in $GRASSDATA (default ~/grassdata; missing ones are downloaded).

The notebooks are written for Google Colab. Each one is executed on a
temporary copy under tests/output/notebooks/<name>/ with these changes, so
the notebooks in course/ are never modified:

- cells that install software (apt, pip, condacolab) are skipped
- the cell that downloads a sample dataset is skipped; the dataset is copied
  from $GRASSDATA into the working directory instead
- the Colab directory /content is replaced by the working directory

Every cell runs even if an earlier one failed. The executed notebook and a
results.json with one entry per code cell are written to the working
directory. Exits non-zero if any cell raised an error.

By default the *_Tutorial and *_Assignment notebooks are run. The older
notebooks (3B, 5A_ASCII, 6, 7A, 7B, Optional_SIMWE) open a mapset in the
author's own ~/grassdata and are run only when named.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "tests" / "output" / "notebooks"
GRASSDATA = Path(os.environ.get("GRASSDATA", Path.home() / "grassdata"))
DATA_URL = "https://grass.osgeo.org/sampledata/north_carolina/{}.tar.gz"
CELL_TIMEOUT = int(os.environ.get("CELL_TIMEOUT", "1800"))

INSTALL = re.compile(
    r"^\s*[!%]?\s*(sudo\s+)?(apt|apt-get|add-apt-repository|lsb_release|pip|mamba|conda)\b|condacolab",
    re.MULTILINE,
)
DOWNLOAD = re.compile(r"g\.download\.project\s+url=\S*/(\w+)\.tar\.gz")
SHELL_ERROR = re.compile(
    r"^(ERROR: .*|.*command not found.*|.*No such file or directory.*)$", re.MULTILINE
)
SKIPPED = "# skipped by tests/run_notebooks.py: {}\n"


def dataset(name):
    """Return the path of a sample dataset, downloading it once if needed."""
    path = GRASSDATA / name
    if not path.is_dir():
        GRASSDATA.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "grass",
                "--tmp-project",
                "XY",
                "--exec",
                "g.download.project",
                f"url={DATA_URL.format(name)}",
                f"path={GRASSDATA}",
            ],
            check=True,
        )
    return path


def prepare(source, work):
    """Copy a notebook and its inputs to `work`; return the adapted notebook."""
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    for item in source.parent.iterdir():
        if item.name == "inputs":
            shutil.copytree(item, work / "inputs")
        elif item.suffix in {".png", ".txt"}:
            shutil.copy2(item, work / item.name)
    notebook = nbformat.read(source, as_version=4)
    for cell in notebook.cells:
        if cell.cell_type != "code":
            continue
        download = DOWNLOAD.search(cell.source)
        if download:
            name = download.group(1)
            if not (work / name).exists():
                shutil.copytree(dataset(name), work / name, symlinks=True)
            cell.source = SKIPPED.format(f"{name} copied from {GRASSDATA}")
        elif INSTALL.search(cell.source):
            cell.source = SKIPPED.format("software installation")
        else:
            cell.source = cell.source.replace("/content", str(work))
        cell.outputs = []
    return notebook


def text_of(outputs):
    parts = []
    for output in outputs:
        if output.output_type == "stream":
            parts.append(output.text)
        elif output.output_type in {"execute_result", "display_data"}:
            parts.append(output.data.get("text/plain", ""))
    return "".join(parts)


def run(source):
    work = OUT / source.stem
    notebook = prepare(source, work)
    client = NotebookClient(
        notebook,
        timeout=CELL_TIMEOUT,
        kernel_name="python3",
        allow_errors=True,
        resources={"metadata": {"path": str(work)}},
    )
    crashed = None
    try:
        client.execute()
    except Exception as error:  # noqa: BLE001 - kernel died or a cell timed out
        crashed = f"{type(error).__name__}: {error}"
    nbformat.write(notebook, work / source.name)
    cells = []
    for index, cell in enumerate(notebook.cells):
        if cell.cell_type != "code" or not cell.source.strip():
            continue
        errors = [o for o in cell.outputs if o.output_type == "error"]
        output = text_of(cell.outputs)
        # A failing `!command` does not raise in Python; look at what it printed.
        shell_error = SHELL_ERROR.search(output)
        if cell.source.startswith("# skipped by tests/"):
            status = "skip"
        elif errors or shell_error:
            status = "error"
        else:
            status = "ok"
        cells.append(
            {
                "cell": index,
                "status": status,
                "source": cell.source,
                "output": output,
                "error": (
                    f"{errors[0].ename}: {errors[0].evalue}"
                    if errors
                    else shell_error.group(0).strip()
                    if shell_error
                    else ""
                ),
            }
        )
    (work / "results.json").write_text(
        json.dumps({"crashed": crashed, "cells": cells}, indent=1)
    )
    return cells, crashed


def main():
    available = sorted((REPO / "course" / "topics").glob("*/assignments/*.ipynb"))
    names = sys.argv[1:]
    if names:
        selected = [path for path in available if path.stem in names]
    else:
        selected = [
            path
            for path in available
            if re.search(r"_(Tutorial|Assignment)$", path.stem)
        ]
    failed = False
    print(f"{'notebook':<24}{'ok':>6}{'error':>7}{'skip':>6}")
    for source in selected:
        cells, crashed = run(source)
        count = {
            key: sum(cell["status"] == key for cell in cells)
            for key in ("ok", "error", "skip")
        }
        print(
            f"{source.stem:<24}{count['ok']:>6}{count['error']:>7}{count['skip']:>6}"
            + (f"  {crashed[:80]}" if crashed else ""),
            flush=True,
        )
        failed = failed or bool(count["error"]) or bool(crashed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
