#!/usr/bin/env bash
set -euo pipefail
umask 077

die() { printf '%s\n' "$1" >&2; exit 2; }
[[ $# -eq 5 && "$5" == --consent-to-source ]] || die 'Usage: bash tools/save_private_report.sh FIELD START END OUTPUT --consent-to-source'
[[ "$1" = /* && "$4" = /* ]] || die 'Use absolute paths for the field and the output'
[[ "$2" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ && "$3" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || die 'Use YYYY-MM-DD dates'
[[ -f "$1" && -r "$1" ]] || die 'The approved field file is not readable'
self=$(realpath -e -- "$0")
repo=$(dirname -- "$(dirname -- "$self")")
dir=$(realpath -e -- "$(dirname -- "$4")")
name=$(basename -- "$4")
[[ "$name" == *.md && "$name" != .md ]] || die 'Choose a new Markdown filename'
[[ -d "$dir" && -O "$dir" && "$(stat -c '%a' -- "$dir")" == 700 ]] || die 'Use your own existing private directory with mode 700'
case "$dir/" in "$repo/"*) die 'Keep reports outside the project directory';; esac
out="$dir/$name"
[[ ! -e "$out" && ! -L "$out" ]] || die 'Report already exists; choose a new name'
tmp=$(mktemp -- "$dir/.geoagri-report.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
trap 'exit 130' INT; trap 'exit 143' TERM
/usr/bin/python3 "$repo/pipeline.py" --geojson "$1" --consent-to-source --start "$2" --end "$3" --private-report > "$tmp"
[[ -s "$tmp" ]] || die 'No report was produced'
# Publish only a completed report and never overwrite a concurrent file or link.
ln -T -- "$tmp" "$out"
printf '%s\n' 'Private report saved.'
