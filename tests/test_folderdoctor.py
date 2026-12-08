import json
import os
import tempfile
import unittest
from pathlib import Path
from folderdoctor import scan, category, main
from contextlib import redirect_stdout
from io import StringIO


class FolderTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)

    def put(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def test_same_size_is_not_duplicate(self):
        self.put("a.txt", b"abc")
        self.put("b.txt", b"xyz")
        self.assertEqual(scan(self.root)["duplicate_groups"], [])

    def test_duplicate_and_large_files(self):
        self.put("a.txt", b"abc")
        self.put("b.txt", b"abc")
        report = scan(self.root, large_bytes=2)
        self.assertEqual(report["duplicate_groups"][0]["paths"], ["a.txt", "b.txt"])
        self.assertEqual(len(report["large_files"]), 2)
        self.assertEqual(report["total_bytes"], 6)

    def test_preview_does_not_change_files(self):
        self.put("a.JPG", b"photo")
        self.put("b.pdf", b"doc")
        before = sorted(p.name for p in self.root.iterdir())
        report = scan(self.root)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), before)
        self.assertEqual(len(report["organisation_preview"]), 2)
        self.assertEqual(category(Path("a.JPG")), "Images")

    def test_existing_destination(self):
        self.put("a.txt", b"one")
        self.put("Organised/Documents/a.txt", b"two")
        report = scan(self.root, recursive=True)
        self.assertEqual(report["files"], 1)
        self.assertIn("a (1).txt", report["organisation_preview"][0]["proposed_destination"])

    def test_recursive_and_hidden(self):
        self.put("nested/a.txt", b"one")
        self.put(".hidden", b"two")
        self.assertEqual(scan(self.root)["files"], 0)
        self.assertEqual(scan(self.root, recursive=True)["files"], 1)

    def test_hash_budget(self):
        self.put("a.txt", b"abc")
        self.put("b.txt", b"abc")
        r = scan(self.root, hash_limit=2)
        self.assertEqual(r["duplicate_groups"], [])
        self.assertEqual(r["skipped_large_duplicate_candidates"], 2)

    def test_symlink_and_hardlink(self):
        p = self.put("a.txt", b"abc")
        try:
            os.link(p, self.root / "hard.txt")
        except OSError:
            self.skipTest("Hardlinks unavailable")
        try:
            (self.root / "link.txt").symlink_to(p)
        except OSError:
            pass
        r = scan(self.root)
        self.assertEqual(r["files"], 2)
        self.assertEqual(r["duplicate_groups"], [])

    def test_json_cli_and_limit(self):
        self.put("a.txt", b"a")
        self.put("b.txt", b"b")
        with self.assertRaises(ValueError):
            scan(self.root, max_files=1)
        buf = StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main([str(self.root)]), 0)
        self.assertEqual(json.loads(buf.getvalue())["files"], 2)


if __name__ == "__main__":
    unittest.main()
