#!/usr/bin/env bash
# Builds the course Python environment inside the devcontainer. Runs once, when
# the container is created (or rebuilt).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

VENV="$REPO_ROOT/.venv"
PY="$VENV/bin/python"

echo "==> Creating .venv (system site packages expose the image's GDAL bindings and numpy)"
uv venv --python /usr/bin/python3 --system-site-packages "$VENV"

echo "==> Installing site and notebook requirements"
uv pip install --python "$PY" -r requirements.txt -r tests/requirements.txt

mkdir -p "$HOME/grassdata"

echo
echo "==> Environment"
# sed instead of head: head closes the pipe early, which trips SIGPIPE under
# `set -o pipefail`.
grass --version | sed -n '1p'
gdalinfo --version
echo "Quarto $(quarto --version)"
"$PY" --version
echo
echo "GRASS database directory: $HOME/grassdata (empty)"
echo "Course data: bash .devcontainer/get-course-data.sh"
