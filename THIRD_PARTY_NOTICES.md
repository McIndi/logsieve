# Third-party notices

## Product licence

LogSieve is licensed under the MIT licence. See `LICENSE.txt`. The copyright
holder is McIndi Solutions, LLC.

## What ships

LogSieve is static HTML, CSS and JavaScript that runs in the browser. It
bundles no third-party library, font, image or script, and it loads nothing
from another origin. No third-party licence text is required, because no
third-party code is distributed. `tools/check_licenses.py` fails CI if a
shipped file loads code from another origin or carries a third-party licence
header, and if a dependency file such as `package.json` appears.

## Software bill of materials

Each release carries a CycloneDX 1.6 JSON file, `logsieve.cdx.json`, next to
`LICENSE.txt` and this file. It names the application and hashes each shipped
file. It has no required components. Build and check instructions are in
`sbom/README.md`.

This file is checked against `sbom/dependencies.json` by
`python tools/notices.py --check`. Do not edit the table by hand: run
`python tools/notices.py --write`.

## Test-only tools

The browser rendering test uses Playwright. It is installed in CI outside the
repository and is not part of any release. It is listed so the record is
complete. Apache-2.0 asks that a copy of the licence and any NOTICE file go
with redistributed copies. Nothing is redistributed here, so neither is
shipped.

## Known gap

This is the first level of the licence policy. It does not inventory the
native libraries inside Playwright's per-platform builds, the contents of the
CI container images (`node` and the Playwright image, with Chromium, Debian
packages and their source offers), or download hashes for test tools. That
work is tracked as Level 2 (item 89). None of it is part of a LogSieve
release.

## Packages

| Scope | Name | Version | Declared licence | Relation |
| --- | --- | --- | --- | --- |
| test-only | fsevents | 2.3.2 | MIT | transitive |
| test-only | playwright | 1.58.2 | Apache-2.0 | direct |
| test-only | playwright-core | 1.58.2 | Apache-2.0 | transitive |

No shipped third-party packages.

## Reviewed packages

None. Every declared licence is on the allow list.

## Open items

A line that starts an item with the word OPEN and a colon names a
component and the fact still missing. Such lines are allowed in the
source repository. `tools/check_notices_open.py` fails a release while
any remain. There are none now.
