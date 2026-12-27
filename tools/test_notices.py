"""Tests for tools/notices.py, tools/make_sbom.py and tools/check_notices_open.py."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_notices_open as cno  # noqa: E402
import make_sbom  # noqa: E402
import notices  # noqa: E402


class Notices(unittest.TestCase):
    def test_committed_notices_match(self):
        self.assertEqual(notices.check(make_sbom.build()), [])

    def test_render_equals_committed_file(self):
        self.assertEqual(notices.render(), notices.NOTICES.read_text(encoding="utf-8"))

    def test_sbom_with_extra_or_missing_component_fails(self):
        bom = make_sbom.build()
        bom["components"].append({"name": "evil", "version": "1", "scope": "required"})
        self.assertTrue(notices.check(bom))
        bom = make_sbom.build()
        bom["components"].pop()
        self.assertTrue(notices.check(bom))

    def test_test_only_not_marked_required(self):
        bom = make_sbom.build()
        self.assertTrue(bom["components"])
        self.assertTrue(all(c["scope"] == "excluded" for c in bom["components"]))
        self.assertEqual(bom["specVersion"], "1.6")

    def test_sbom_hashes_shipped_files_only(self):
        names = {f["name"] for f in make_sbom.build()["metadata"]["component"]["components"]}
        self.assertIn("logsieve.js", names)
        self.assertFalse([n for n in names if n.startswith(("tests/", "tools/"))])

    def test_sbom_is_reproducible(self):
        self.assertEqual(make_sbom.build(version="1"), make_sbom.build(version="1"))


class OpenItems(unittest.TestCase):
    def test_open_marker(self):
        self.assertEqual(cno.open_items("fine\n* OPEN: lib x\n"), [(2, "* OPEN: lib x")])
        self.assertEqual(cno.open_items("no open items here"), [])

    def test_committed_notices_have_none(self):
        self.assertEqual(cno.open_items(notices.NOTICES.read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
