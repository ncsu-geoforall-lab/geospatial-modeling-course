#!/usr/bin/env bash
# Downloads the North Carolina sample dataset (~150 MB) into ~/grassdata. All
# assignments start from this project. Run it on demand; it is not part of
# container creation.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GRASSDATA="$HOME/grassdata"

# Single source of truth for dataset URLs is _variables.yml.
URL="$(awk '/^[[:space:]]*nc_spm_08_grass7:/ {gsub(/"/, "", $2); print $2; exit}' "$REPO_ROOT/_variables.yml")"
if [ -z "$URL" ]; then
    echo "Could not read data.nc_spm_08_grass7 from _variables.yml" >&2
    exit 1
fi

if [ -d "$GRASSDATA/nc_spm_08_grass7" ]; then
    echo "$GRASSDATA/nc_spm_08_grass7 already exists, nothing to do."
    exit 0
fi

mkdir -p "$GRASSDATA"
echo "==> Downloading $URL"
curl -fL --progress-bar -o "$GRASSDATA/nc_spm_08_grass7.zip" "$URL"

echo "==> Unpacking into $GRASSDATA"
unzip -q "$GRASSDATA/nc_spm_08_grass7.zip" -d "$GRASSDATA"
rm "$GRASSDATA/nc_spm_08_grass7.zip"

echo
echo "Start GRASS with:"
echo "  grass $GRASSDATA/nc_spm_08_grass7/PERMANENT"
