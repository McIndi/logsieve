#!/usr/bin/env bash
# Attach the SBOM files to an existing GitHub release.
#
#     bash tools/upload_release_assets.sh <tag> [--dry-run]
#
# Each file must be a regular file in sbom/dist/ (made by tools/build_sbom.sh,
# which runs the licence, notices and OPEN-lines checks). There is no
# --clobber: a second upload of the same name fails, so a published asset is
# never replaced silently.
set -euo pipefail

tag="${1:?usage: upload_release_assets.sh <tag> [--dry-run]}"
dry="${2:-}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dist="$root/sbom/dist"
assets=(logsieve.cdx.json THIRD_PARTY_NOTICES.md LICENSE.txt)

paths=()
for name in "${assets[@]}"; do
  if [ ! -f "$dist/$name" ]; then
    echo "missing release asset (not a regular file): $dist/$name" >&2
    exit 1
  fi
  paths+=("$dist/$name")
done

extra="$(cd "$dist" && ls -A | grep -vxF -f <(printf '%s\n' "${assets[@]}") || true)"
if [ -n "$extra" ]; then
  echo "files in sbom/dist not in the asset list: $extra" >&2
  exit 1
fi

if [ "$dry" = "--dry-run" ]; then
  echo "DRY RUN: gh release upload $tag ${assets[*]}"
  for p in "${paths[@]}"; do
    printf '%s  %s bytes\n' "$(basename "$p")" "$(wc -c < "$p" | tr -d ' ')"
  done
  exit 0
fi

gh release upload "$tag" "${paths[@]}"
