# Software bill of materials

Each release carries a CycloneDX 1.6 JSON SBOM, `logsieve.cdx.json`, next to
`LICENSE.txt` and `THIRD_PARTY_NOTICES.md`.

LogSieve is static HTML, CSS and JavaScript. It has no runtime dependency, no
`package.json` and no lock file. So `cyclonedx-py` and `@cyclonedx/cyclonedx-npm`
have nothing to read. `sbom/dependencies.json` lists every declared dependency
by hand, and `tools/make_sbom.py` writes the SBOM from it. The application
component carries the SHA-256 of each shipped file. Playwright and its
dependencies appear with scope `excluded`: CI uses them, no release ships them.

## Build

    bash tools/build_sbom.sh [version]

Needs Python 3.9 or newer. It runs the licence check, builds `sbom/dist/`,
then runs the notices check and the OPEN-lines gate (`tools/check_notices_open.py`).
The `Release assets` workflow runs it when a release is published, then
`tools/upload_release_assets.sh` attaches `logsieve.cdx.json`,
`THIRD_PARTY_NOTICES.md` and `LICENSE.txt`. There is no `--clobber`.
A failed gate stops the workflow before any upload. LogSieve publishes no
wheel, binary or image.

## Check

    python tools/check_licenses.py
    python tools/notices.py --check
    python -m unittest discover -s tools -p "test_*.py"

The check fails on a blocked licence, on LGPL or MPL-2.0 without a
`REVIEWED_PACKAGES` entry for the exact version, on a missing licence, on a
shipped file that loads from another origin or carries a third-party licence
header, on a dependency file, and when the Playwright pin in `ci.yml` differs
from the manifest.

## When you change a dependency

1. Edit `sbom/dependencies.json`. Add a `REVIEWED_PACKAGES` entry if the check asks.
2. Run `python tools/notices.py --write`.
3. Run `bash tools/build_sbom.sh`.
