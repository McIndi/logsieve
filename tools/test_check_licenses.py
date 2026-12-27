"""Tests for tools/check_licenses.py. Run: python -m unittest discover -s tools -p "test_*.py"

Uses temporary folders and fake manifests only. Nothing is installed or downloaded.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_licenses as cl  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def dep(lic, name="x", version="1"):
    return {"runtime": [{"name": name, "version": version, "licenses": [lic]}]}


class AllowList(unittest.TestCase):
    def test_permissive_passes(self):
        for lic in ("MIT", "BSD-3-Clause", "Apache-2.0", "ISC", "ZPL-2.1", "BSD-3-Clause AND TCL",
                    "BlueOak-1.0.0", "OLDAP-2.8", "Apache-2.0 OR BSD-3-Clause", "MIT AND (ISC OR Zlib)"):
            self.assertEqual(cl.check_manifest(dep(lic)), [], lic)

    def test_blocked_fail(self):
        for lic in ("GPL-3.0-only", "AGPL-3.0-or-later", "SSPL-1.0", "EUPL-1.2", "CC-BY-SA-4.0",
                    "CC-BY-NC-4.0", "CC-BY-ND-4.0", "LicenseRef-commercial", "MIT AND GPL-2.0-only",
                    "MIT OR GPL-3.0-only", "MIT; GPL", "UNKNOWN", ""):
            self.assertTrue(cl.check_manifest(dep(lic)), lic)

    def test_lgpl_and_mpl_need_review(self):
        for lic in ("LGPL-3.0-only", "LGPL-2.1-or-later", "MPL-2.0"):
            self.assertTrue(cl.check_manifest(dep(lic)), lic)

    def test_review_matches_exact_version(self):
        cl.REVIEWED_PACKAGES[("x", "1")] = "test"
        try:
            self.assertEqual(cl.check_manifest(dep("LGPL-3.0-only")), [])
            self.assertTrue(cl.check_manifest(dep("LGPL-3.0-only", version="2")))
        finally:
            del cl.REVIEWED_PACKAGES[("x", "1")]

    def test_no_licence_and_duplicate_fail(self):
        self.assertTrue(cl.check_manifest({"runtime": [{"name": "x", "version": "1", "licenses": []}]}))
        self.assertTrue(cl.check_manifest({"runtime": [{"name": "x", "version": "1", "licenses": ["MIT"]}],
                                           "test_only": [{"name": "x", "version": "1", "licenses": ["MIT"]}]}))

    def test_blocked_licence_in_test_only_still_fails(self):
        self.assertTrue(cl.check_manifest({"test_only": [{"name": "t", "version": "1", "licenses": ["GPL-3.0-only"]}]}))


class Tree(unittest.TestCase):
    def make(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for rel, text in files.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        return root

    def test_clean_tree(self):
        root = self.make({"index.html": '<a href="https://github.com/McIndi/logsieve">x</a><script src="a.js"></script>',
                          "a.js": "// Copyright 2026 McIndi\nfetch('data.json')"})
        self.assertEqual(cl.check_shipped(root), [])

    def test_external_loads_fail(self):
        for text in ('<script src="https://cdn.example/x.js"></script>',
                     '<link rel="stylesheet" href="//cdn.example/x.css">',
                     "@import url('https://fonts.example/f.css');",
                     "importScripts('https://cdn.example/x.js')",
                     "import('https://cdn.example/x.js')",
                     "fetch('https://api.example/x')"):
            root = self.make({"a.js": text})
            self.assertTrue(cl.check_shipped(root), text)

    def test_third_party_header_fails(self):
        root = self.make({"lib.js": "/*! lib v1 | (c) 2020 Someone | MIT */"})
        self.assertTrue(cl.check_shipped(root))
        root = self.make({"lib.js": "/** @license MIT */"})
        self.assertTrue(cl.check_shipped(root))

    def test_tests_and_tools_are_not_shipped(self):
        root = self.make({"tests/a.js": "fetch('https://x.example/')", "tools/b.js": "// (c) 2020 Other"})
        self.assertEqual(cl.check_shipped(root), [])

    def test_dependency_file_fails(self):
        for name in ("package.json", "package-lock.json", "requirements.txt", "sub/requirements-dev.txt", "go.mod"):
            self.assertTrue(cl.check_dependency_files(self.make({name: "{}"})), name)

    def test_playwright_pin_mismatch_fails(self):
        manifest = {"test_only": [{"name": "playwright", "version": "1.58.2"}]}
        ok = "npm install playwright@1.58.2\nimage: mcr.microsoft.com/playwright:v1.58.2-noble@sha256:x"
        for ci, bad in ((ok, False), (ok.replace("npm install playwright@1.58.2", "npm install playwright@1.59.0"), True)):
            root = self.make({".github/workflows/ci.yml": ci})
            self.assertEqual(bool(cl.check_playwright_pin(root, manifest)), bad)


class Repository(unittest.TestCase):
    def test_this_repository_passes(self):
        self.assertEqual(cl.run(ROOT), [])


if __name__ == "__main__":
    unittest.main()
