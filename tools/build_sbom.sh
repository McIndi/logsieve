#!/usr/bin/env bash
# Build the release SBOM files into sbom/dist/. Run from the repository root:
#
#     bash tools/build_sbom.sh [version]
#
# Needs Python 3.9 or newer and nothing else. The SBOM is written by
# tools/make_sbom.py from sbom/dependencies.json: LogSieve has no package
# manager manifest, so cyclonedx-py and cyclonedx-npm have nothing to read.
# The licence check, the notices check and the OPEN-lines gate run after the
# build and fail the script, so a release never goes out past them.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
version="${1:-unreleased}"
out="$root/sbom/dist"
rm -rf "$out"
mkdir -p "$out"

python3 "$root/tools/check_licenses.py"
python3 "$root/tools/make_sbom.py" "$out/logsieve.cdx.json" "$version"
cp "$root/LICENSE.txt" "$root/THIRD_PARTY_NOTICES.md" "$out/"
python3 "$root/tools/notices.py" --check "$out/logsieve.cdx.json"
python3 "$root/tools/check_notices_open.py"
ls -l "$out"
