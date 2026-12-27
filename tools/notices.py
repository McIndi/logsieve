"""Write or check THIRD_PARTY_NOTICES.md.

    python tools/notices.py --write
    python tools/notices.py --check [sbom/dist/logsieve.cdx.json]

The package table comes from sbom/dependencies.json. The check passes only
when the table lists exactly the declared dependencies, and, if an SBOM file
is given, when that SBOM holds exactly the same packages with the same scope.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_licenses  # noqa: E402

NOTICES = ROOT / "THIRD_PARTY_NOTICES.md"
MANIFEST = ROOT / "sbom" / "dependencies.json"

HEADER = """# Third-party notices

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
"""


def _norm(name: str) -> str:
    return name.lower()


def rows() -> list[tuple[str, str, str, str, str]]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    out = []
    for scope, section in (("shipped", "runtime"), ("test-only", "test_only")):
        for d in manifest[section]:
            out.append((scope, d["name"], d["version"], ", ".join(d["licenses"]),
                        "direct" if d.get("direct") else "transitive"))
    return sorted(out, key=lambda r: (r[0], r[1].lower()))


def render() -> str:
    out = [HEADER, "## Packages\n",
           "| Scope | Name | Version | Declared licence | Relation |",
           "| --- | --- | --- | --- | --- |"]
    out += [f"| {s} | {n} | {v} | {lic} | {rel} |" for s, n, v, lic, rel in rows()]
    if not any(r[0] == "shipped" for r in rows()):
        out += ["", "No shipped third-party packages."]
    out += ["", "## Reviewed packages", ""]
    reviewed = sorted(check_licenses.REVIEWED_PACKAGES.items())
    if not reviewed:
        out.append("None. Every declared licence is on the allow list.")
    for (name, ver), why in reviewed:
        out.append(f"* `{name} {ver}`: {why}")
    out += ["", "## Open items", "",
            "A line that starts an item with the word OPEN and a colon names a",
            "component and the fact still missing. Such lines are allowed in the",
            "source repository. `tools/check_notices_open.py` fails a release while",
            "any remain. There are none now."]
    return "\n".join(out) + "\n"


def table_entries(text: str) -> set[tuple[str, str, str, str]]:
    found = set()
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0] in ("shipped", "test-only"):
            found.add((cells[0], _norm(cells[1]), cells[2], cells[3]))
    return found


def check(bom: dict | None) -> list[str]:
    if not NOTICES.exists():
        return ["THIRD_PARTY_NOTICES.md is missing"]
    have = table_entries(NOTICES.read_text(encoding="utf-8"))
    want = {(s, _norm(n), v, lic) for s, n, v, lic, _ in rows()}
    problems = [f"notices lack: {k}" for k in sorted(want - have)]
    problems += [f"notices list something not declared: {k}" for k in sorted(have - want)]
    if bom is not None:
        scope = {"required": "shipped", "excluded": "test-only"}
        actual = {(scope.get(c.get("scope"), "?"), _norm(c["name"]), c.get("version", ""))
                  for c in bom.get("components", [])}
        expected = {(s, n, v) for s, n, v, _ in want}
        problems += [f"SBOM lacks: {k}" for k in sorted(expected - actual)]
        problems += [f"SBOM has an undeclared component: {k}" for k in sorted(actual - expected)]
        if bom.get("specVersion") != "1.6" or bom.get("bomFormat") != "CycloneDX":
            problems.append("SBOM is not CycloneDX 1.6")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("sbom", nargs="?", help="--check only: SBOM file to compare")
    args = ap.parse_args(argv)
    if args.write == args.check:
        ap.error("give exactly one of --write or --check")
    if args.write:
        NOTICES.write_text(render(), encoding="utf-8", newline="\n")
        print(f"wrote {NOTICES.name}")
        return 0
    bom = json.loads(Path(args.sbom).read_text(encoding="utf-8")) if args.sbom else None
    problems = check(bom)
    for p in problems:
        print(p)
    if problems:
        return 1
    print("THIRD_PARTY_NOTICES.md matches sbom/dependencies.json and the SBOM.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
