#!/usr/bin/env bash
# Run only for an explicitly trusted local review commit.
set -euo pipefail

if [[ $# -ne 1 || ! $1 =~ ^[[:xdigit:]]{40}$ ]]; then
  printf '%s\n' 'Usage: bash tests/operator_archive.sh <trusted-full-commit-sha>' >&2
  exit 2
fi
root="$(git rev-parse --show-toplevel)"
commit="$(git -C "$root" rev-parse --verify --end-of-options "$1^{commit}")"
[[ "${commit,,}" == "${1,,}" ]] || exit 2
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT

# No working-tree files, local changes, or Git credentials enter the archive.
git -C "$root" archive --format=tar "$commit" > "$tmp/review.tar"
digest="$(sha256sum "$tmp/review.tar")"
mkdir -- "$tmp/extracted"
tar -xf "$tmp/review.tar" -C "$tmp/extracted"
(
  cd "$tmp/extracted"
  [[ ! -e .git ]]
  "${GEOAGRI_PYTHON:-/usr/bin/python3}" -B tests/operator_delivery.py
)
printf 'accepted_commit=%s\narchive_sha256=%s\n' "$commit" "${digest%% *}"
