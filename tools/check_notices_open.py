"""Fail while THIRD_PARTY_NOTICES.md has an open item.

    python tools/check_notices_open.py [path]

An open item is a line containing "OPEN:" (a component and the fact still
missing). Open items are fine in the source repository. A closed-build release
must not go out while any remain, so the release workflow calls this script in
the closed-build path.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "THIRD_PARTY_NOTICES.md"
MARKER = re.compile(r"\bOPEN:")


def open_items(text: str) -> list[tuple[int, str]]:
    return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1)
            if MARKER.search(line)]


def main(argv=None) -> int:
    path = Path((argv or sys.argv[1:] or [DEFAULT])[0])
    items = open_items(path.read_text(encoding="utf-8"))
    for n, line in items:
        print(f"{path.name}:{n}: {line}")
    if items:
        print(f"{len(items)} open item(s). A closed-build release is blocked.")
        return 1
    print("No open items in the notices.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
