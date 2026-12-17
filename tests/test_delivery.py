import tempfile
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import batches
import validate_pack
import framework


class Delivery(unittest.TestCase):
    def test_transcript_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, work = Path(tmp)/"src", Path(tmp)/"out"
            root.mkdir()
            folder = work/"转写"
            folder.mkdir(parents=True)
            audio = root/"录音.mp3"
            audio.write_bytes(b"original")
            old = batches.scan(root, work, {}, 256)
            note = folder/"S001.md"
            note.write_text("课堂重点"*100, encoding="utf8")
            data = batches.scan(root, work, old, 256)
            self.assertGreater(len(list(batches.pending(work,data))), 1)
            same = batches.scan(root, work, data, 256)
            self.assertEqual(data["sources"], same["sources"])
            audio.write_bytes(b"updated")
            changed = batches.scan(root, work, same, 256)
            self.assertEqual(list(batches.pending(work,changed)), [])
            self.assertTrue(changed["transcript_warnings"])

    def test_empty_answer(self):
        for value in ("", "……", "待补", "___"):
            self.assertTrue(validate_pack.validate("[Q-001] [Must] 题目\n来源：S001 p2\n背诵答案："+value))

    def test_locator(self):
        self.assertTrue(validate_pack.validate("[Q-001] [Must] 题目\n来源：S001\n背诵答案：有答案"))

    def test_html_escapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            framework.render({"title":"测试","question":"主线","branches":[
                {"name":"章节","steps":["<script>"],"source":"S001 p2"}]},Path(tmp),"html")
            page = next(Path(tmp).glob("*.html")).read_text(encoding="utf8")
            self.assertIn("&lt;script&gt;",page)
            self.assertFalse(list(Path(tmp).glob("*.pdf")))
