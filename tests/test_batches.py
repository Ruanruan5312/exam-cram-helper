import sys
import unittest
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from batches import scan, pending


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "资料"
        self.work = Path(tmp.name) / "work"
        self.root.mkdir()
        self.work.mkdir()

    def test_resume(self):
        p = self.root / "笔记.md"
        p.write_text("考点" * 400, encoding="utf8")
        first = scan(self.root, self.work, {}, 256)
        keys = list(pending(self.work, first))
        self.assertGreater(len(keys), 1)
        for key in keys:
            self.assertLessEqual(len((self.work / (key+".txt")).read_text(encoding="utf8")), 256)
            loc = (self.work / (key+".txt")).read_text(encoding="utf8").split("]",1)[0].split(" ",1)[1]
            (self.work / (key+".md")).write_text(f"章节一|{loc}|来源笔记的考点|待定", encoding="utf8")
        (self.root / "a.txt").write_text("new")
        second = scan(self.root, self.work, first, 256)
        self.assertEqual(len(list(pending(self.work, second))), 1)
        p.write_text("changed")
        third = scan(self.root, self.work, second, 256)
        self.assertEqual(len(list(pending(self.work, third))), 2)
        self.assertEqual(third["ids"]["笔记.md"], "S001")

    def test_duplicate_and_blocked(self):
        for name in ["a.md", "b.md", ".private"]:
            (self.root / name).write_text("xyz")
        (self.root / "c.png").write_bytes(b"image")
        rows = scan(self.root, self.work, {}, 256)["sources"]
        self.assertEqual([r["status"] for r in rows], ["extracted", "duplicate", "blocked"])

