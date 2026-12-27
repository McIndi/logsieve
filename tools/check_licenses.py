"""Allow-list licence check for the dependencies LogSieve declares.

LogSieve is static HTML, CSS and JavaScript. It ships no third-party code and
has no package.json, lock file or requirements file. Its only dependency is
the Playwright test tool, declared in sbom/dependencies.json and used in CI.
The check has four parts.

1. Every entry of sbom/dependencies.json has a licence that is on the allow
   list, or a REVIEWED_PACKAGES entry for the exact version.
2. Every shipped file (HTML, CSS, JS) loads nothing from another origin and
   carries no third-party licence header. A new library has to be declared,
   because it cannot get in unseen.
3. No dependency file (package.json, lock files, requirements*.txt) exists
   unless this check is extended to read it.
4. The Playwright version pinned in .github/workflows/ci.yml matches the
   manifest.

Run: python tools/check_licenses.py

Policy (McIndi, approved 2026-12-23). Accepted without review: MIT, MIT-0,
BSD-2-Clause, BSD-3-Clause, ISC, Zlib, 0BSD, Unlicense, CC0-1.0, Apache-2.0,
PSF, HPND, ZPL-2.1, TCL, BlueOak-1.0.0, OLDAP-2.8. LGPL, MPL-2.0, dual
licences with an option outside this list, CC BY and a missing licence need a
REVIEWED_PACKAGES entry for the exact version. GPL, AGPL, SSPL, EUPL,
CC BY-SA/NC/ND and non-commercial terms stay blocked.

A declaration passes when it is one allowed identifier, or an SPDX expression
where every AND operand and every OR option is allowed. "MIT OR GPL-3.0-only"
fails until a REVIEWED_PACKAGES entry names the licence chosen. WITH
exceptions, LicenseRef-*, UNKNOWN, semicolons, slashes, commas and unbalanced
expressions fail closed. AND and OR count only as uppercase words.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_SPDX = [
    "MIT", "MIT-0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Apache-2.0",
    "PSF-2.0", "Zlib", "Unlicense", "0BSD", "Python-2.0", "HPND", "ZPL-2.1",
    "TCL", "BlueOak-1.0.0", "OLDAP-2.8",
    "CC0-1.0", "CNRI-Python",
]
_LEGACY = [
    "MIT License", "BSD", "BSD License", "BSD 2-Clause", "BSD 3-Clause",
    "BSD 2-Clause License", "BSD 3-Clause License", "New BSD License",
    "Simplified BSD License", "Apache 2.0", "Apache License 2.0",
    "Apache License, Version 2.0", "Apache Software License", "Apache-2",
    "ISC License", "ISC License (ISCL)", "PSF", "Python Software Foundation License",
    "zlib/libpng License",
    "The Unlicense (Unlicense)", "Public Domain", "Zope Public License", "Historical Permission Notice and Disclaimer (HPND)",
]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


ALLOWED = {_norm(x).casefold() for x in _SPDX + _LEGACY}

_WORD = re.compile(r"\(|\)|[^\s()]+")


def _tokenize(text: str) -> list[str]:
    """Split into "(", ")", "AND", "OR" and leaves. AND and OR count only as
    whole uppercase words, so an id such as "Foo-AND" or "Foo-OR" stays one
    leaf. Adjacent non-operator words join into one leaf."""
    tokens: list[str] = []
    for word in _WORD.findall(text):
        if word in ("(", ")", "AND", "OR"):
            tokens.append(word)
        elif tokens and tokens[-1] not in ("(", ")", "AND", "OR"):
            tokens[-1] += " " + word
        else:
            tokens.append(word)
    return tokens
_GPL = re.compile(r"(?<![A-Za-z])A?GPL|GNU General Public|GNU Affero", re.IGNORECASE)
_LGPL_NAMES = re.compile(
    r"GNU\s+(?:Library\s+or\s+)?(?:Lesser|Library)\s+General\s+Public"
    r"|(?:Library\s+or\s+)?Lesser\s+General\s+Public|LGPL[\w.+-]*",
    re.IGNORECASE,
)


class _Bad(ValueError):
    pass


_SPDX_ID = re.compile(r"[A-Za-z0-9.+-]+")


def _leaf(text: str) -> bool:
    """True for an allowed leaf. A leaf that is neither allowed nor shaped like
    a plain SPDX id (spaces, ";", "/", "," inside) is malformed: reject the
    whole declaration, even inside an OR."""
    text = text.strip()
    if text.casefold() in ALLOWED:
        return True
    if not _SPDX_ID.fullmatch(text):
        raise _Bad(f"malformed leaf {text!r}")
    return False


def _or(tokens, pos):
    ok, pos = _and(tokens, pos)
    while pos < len(tokens) and tokens[pos] == "OR":
        right, pos = _and(tokens, pos + 1)
        ok = ok and right
    return ok, pos


def _and(tokens, pos):
    ok, pos = _primary(tokens, pos)
    while pos < len(tokens) and tokens[pos] == "AND":
        right, pos = _primary(tokens, pos + 1)
        ok = ok and right
    return ok, pos


def _primary(tokens, pos):
    if pos >= len(tokens):
        raise _Bad("unexpected end")
    token = tokens[pos]
    if token == "(":
        ok, pos = _or(tokens, pos + 1)
        if pos >= len(tokens) or tokens[pos] != ")":
            raise _Bad("missing )")
        return ok, pos + 1
    if token in (")", "AND", "OR"):
        raise _Bad(f"unexpected {token}")
    return _leaf(token), pos + 1


def accepted(declaration: str) -> bool:
    """True when the declaration meets the allow rule in the module docstring."""
    text = _norm(declaration)
    if not text:
        return False
    if text.casefold() in ALLOWED:  # one known identifier or spelling
        return True
    tokens = _tokenize(text)
    try:
        ok, pos = _or(tokens, 0)
        if pos != len(tokens):
            raise _Bad("trailing tokens")
    except _Bad:
        return False
    return ok


# Accepted after a manual check. Key: (lower-case name, exact version).
# Value: the reason, including what was checked. A new version needs a new entry.
REVIEWED_PACKAGES: dict[tuple[str, str], str] = {}

SHIPPED_SUFFIXES = (".html", ".css", ".js")
# Files that are tests or tooling, not part of the shipped application.
NOT_SHIPPED = ("tests/", "tools/", "run_tests.js", ".github/", "test-data/")
DEPENDENCY_FILES = re.compile(
    r"(^|/)(package\.json|package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|"
    r"pnpm-lock\.yaml|requirements[\w.-]*\.txt|pyproject\.toml|Pipfile|"
    r"Cargo\.toml|go\.mod)$")
# Another origin: src/href/@import/import()/fetch with http(s) or a protocol-
# relative URL. Plain <a href> links are navigation, not loads, so only
# resource-loading shapes are matched.
EXTERNAL_LOAD = re.compile(
    r"""(<script[^>]*\bsrc\s*=\s*["']?(?:https?:)?//"""
    r"""|<link[^>]*\bhref\s*=\s*["']?(?:https?:)?//"""
    r"""|<(?:img|iframe|source|audio|video)[^>]*\bsrc\s*=\s*["']?(?:https?:)?//"""
    r"""|@import\s+(?:url\()?["']?(?:https?:)?//"""
    r"""|url\(\s*["']?(?:https?:)?//"""
    r"""|\bimport\s*\(\s*["'](?:https?:)?//"""
    r"""|\bimportScripts\s*\([^)]*["'](?:https?:)?//"""
    r"""|\bfrom\s+["']https?://"""
    r"""|\bfetch\s*\(\s*["'](?:https?:)?//)""",
    re.IGNORECASE)
THIRD_PARTY_HEADER = re.compile(
    r"@license|Licensed under|SPDX-License-Identifier|\(c\)\s*\d{4}|Copyright\s*\(c\)",
    re.IGNORECASE)
OWN_HOLDER = re.compile(r"McIndi", re.IGNORECASE)


def check_manifest(manifest: dict) -> list[str]:
    problems = []
    seen = set()
    for section in ("runtime", "test_only"):
        for dep in manifest.get(section, []):
            name, version = dep.get("name", ""), dep.get("version", "")
            label = f"{name} {version}"
            if not name or not version:
                problems.append(f"{section}: entry without name or version: {dep!r}")
                continue
            if (name.lower(), version) in seen:
                problems.append(f"{label}: listed twice")
            seen.add((name.lower(), version))
            if (name.lower(), version) in REVIEWED_PACKAGES:
                continue
            found = dep.get("licenses") or []
            if not found or not all(accepted(x) for x in found):
                problems.append(
                    f"{label}: licence not accepted ({found}); review it in REVIEWED_PACKAGES")
    return sorted(set(problems))


def shipped_files(root: Path) -> list[Path]:
    out = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if not path.is_file() or rel.startswith(".git/") or rel.startswith("node_modules/"):
            continue
        if rel.endswith(SHIPPED_SUFFIXES) and not rel.startswith(NOT_SHIPPED):
            out.append(path)
    return out


def check_shipped(root: Path) -> list[str]:
    problems = []
    for path in shipped_files(root):
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        m = EXTERNAL_LOAD.search(text)
        if m:
            problems.append(f"{rel}: loads code or assets from another origin: {m.group(0)[:60]!r}; "
                            "declare and review the library first")
        for n, line in enumerate(text.splitlines(), 1):
            if THIRD_PARTY_HEADER.search(line) and not OWN_HOLDER.search(line):
                problems.append(f"{rel}:{n}: looks like a third-party licence or copyright line: "
                                f"{line.strip()[:60]!r}")
    return problems


def check_dependency_files(root: Path) -> list[str]:
    problems = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if rel.startswith((".git/", "node_modules/", "sbom/dist/")) or not path.is_file():
            continue
        if DEPENDENCY_FILES.search(rel):
            problems.append(f"{rel}: a dependency file exists; extend tools/check_licenses.py to read it")
    return problems


def check_playwright_pin(root: Path, manifest: dict) -> list[str]:
    ci = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    pins = set(re.findall(r"playwright@([0-9][^\s]*)", ci))
    pins |= set(re.findall(r"playwright:v([0-9][0-9.]*)-", ci))
    declared = {d["version"] for d in manifest.get("test_only", []) if d["name"] == "playwright"}
    if pins != declared:
        return [f"playwright version in ci.yml {sorted(pins)} differs from sbom/dependencies.json {sorted(declared)}"]
    return []


def run(root: Path) -> list[str]:
    try:
        manifest = json.loads((root / "sbom" / "dependencies.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"sbom/dependencies.json unreadable: {exc}"]
    return (check_manifest(manifest) + check_shipped(root)
            + check_dependency_files(root) + check_playwright_pin(root, manifest))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Accept declared dependencies only if every licence is a known "
                    "permissive licence or the package is reviewed. Fails closed.",
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=Path(__file__).resolve().parents[1], type=Path)
    args = parser.parse_args(argv)
    problems = run(args.root)
    for line in problems:
        print(line)
    if problems:
        print("To review a package: check its licence, then add (name, version): "
              "note to REVIEWED_PACKAGES in tools/check_licenses.py.")
        return 1
    print("All declared dependencies and shipped files pass the licence check.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
