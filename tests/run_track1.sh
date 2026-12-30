#!/usr/bin/env bash
# Run the command examples of the GRASS assignment pages (Track 1).
#
#   tests/run_track1.sh [page ...]        e.g. tests/run_track1.sh map_algebra
#
# Needs GRASS on PATH and the nc_spm_08_grass7 sample dataset in $GRASSDATA
# (default ~/grassdata). Each page runs in its own fresh mapset `test_<page>`
# and in its own directory under tests/output/track1/, where the exported
# maps, results.tsv and commands.log end up. Exits non-zero if any command
# failed.

set -u
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GRASSDATA="${GRASSDATA:-$HOME/grassdata}"
PROJECT="$GRASSDATA/nc_spm_08_grass7"
OUT="$REPO/tests/output/track1"
TIMEOUT="${TIMEOUT:-3600}"
# `timeout` is not part of macOS; run without a limit there.
if command -v timeout > /dev/null; then LIMIT="timeout $TIMEOUT"; else LIMIT=""; fi

if [ ! -d "$PROJECT/PERMANENT" ]; then
    echo "Sample dataset not found: $PROJECT" >&2
    exit 2
fi

if [ "$#" -gt 0 ]; then
    PAGES=()
    for name in "$@"; do
        PAGES+=("$REPO"/course/topics/*/assignments/grass_"${name#grass_}".qmd)
    done
else
    PAGES=("$REPO"/course/topics/*/assignments/grass_*.qmd)
fi

failed=0
printf '%-28s %6s %6s %6s\n' page pass fail skip
for page in "${PAGES[@]}"; do
    name="$(basename "$page" .qmd)"
    name="${name#grass_}"
    work="$OUT/$name"
    mapset="$PROJECT/test_$name"
    rm -rf "$work" "$mapset"
    mkdir -p "$work"
    # students download the linked text files into their working directory
    cp "$(dirname "$page")"/data/* "$work"/ 2>/dev/null
    python3 "$REPO/tests/qmd2tests.py" "$page" > "$work/test.sh"
    grass -c -e "$mapset" > /dev/null 2>&1
    (cd "$work" && $LIMIT grass "$mapset" --exec bash test.sh > session.log 2>&1)
    pass=$(grep -c '^PASS' "$work/results.tsv" 2>/dev/null)
    fail=$(grep -c '^FAIL' "$work/results.tsv" 2>/dev/null)
    skip=$(grep -c '^SKIP' "$work/results.tsv" 2>/dev/null)
    printf '%-28s %6s %6s %6s\n' "$name" "${pass:-0}" "${fail:-0}" "${skip:-0}"
    [ "${fail:-0}" -gt 0 ] && failed=1
    [ "${KEEP_MAPSETS:-0}" = 1 ] || rm -rf "$mapset"
done
exit $failed
