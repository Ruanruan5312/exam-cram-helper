import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from batches import scan, pending
from recall import cards, review, page
from find_evidence import search

PACK = (Path(__file__).parent/"fixtures/sample-pack.md").read_text(encoding="utf8")


class StudyTests(unittest.TestCase):
    def test_learned_and_excluded_absent(self):
        rows = cards(PACK)
        self.assertEqual([r["id"] for r in rows], ["Q-001","Q-002"])
        output = review(rows,{rows[0]["key"]:3,rows[1]["key"]:0},5)
        self.assertNotIn("Q-001", output)
        self.assertIn("Q-002", output)
        self.assertNotIn("Q-003", output)

    def test_version_mismatch(self):
        payload = {cards(PACK)[0]["key"]:1}
        with self.assertRaises(ValueError):
            review(cards(PACK.replace("花芽分化","更新后")),payload,10)

    def test_safe_text(self):
        html = page(cards(PACK.replace("花芽分化", "</script><script>alert(1)</script>")))
        self.assertNotIn("</script><script>",html)

    def test_report_unrated(self):
        rows = cards(PACK)
        self.assertIn("未测",review(rows,{rows[1]["key"]:3},5))

    def test_limited_review(self):
        rows = cards(PACK)
        text = review(rows,{r["key"]:0 for r in rows},1)
        self.assertIn("留到下一轮",text)

    def test_search_current_only(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)/"source"
            w=Path(name)/"work"
            root.mkdir()
            w.mkdir()
            f=root/"讲义.md"
            f.write_text("第一节\n旧考点\n旧考点", encoding="utf8")
            data=scan(root,w,{},256)
            count, rows = search(w,["旧考点"],1)
            self.assertEqual((count,len(rows)),(2,1))
            self.assertIn("L2",rows[0][1])
            self.assertTrue(list(pending(w,data)))
            f.write_text("新考点",encoding="utf8")
            scan(root,w,data,256)
            self.assertEqual(search(w,["旧考点"])[0],0)

    def test_slides(self):
        from pptx import Presentation
        from pptx.util import Inches
        from pptx.dml.color import RGBColor
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)/"src"
            w=Path(name)/"work"
            root.mkdir()
            w.mkdir()
            p=Presentation()
            slide=p.slides.add_slide(p.slide_layouts[0])
            slide.shapes.title.text="范围"
            group=slide.shapes.add_group_shape()
            run=group.shapes.add_textbox(0,0,Inches(5),Inches(1)).text_frame.paragraphs[0].add_run()
            run.text="本次不考"
            run.font.bold=True
            run.font.color.rgb=RGBColor(220,10,10)
            slide.notes_slide.notes_text_frame.text="另有讲解"
            p.save(root/"t.pptx")
            scan(root,w,{},8000,False)
            content=next(w.glob("*.txt")).read_text(encoding="utf8")
            for value in ["〔标题〕范围","本次不考","加粗","DC0A0A","另有讲解"]:
                self.assertIn(value,content)


    def test_every_locator_required(self):
        from validate_pack import validate
        self.assertTrue(validate(PACK.replace("S001 当前考试信息；", "S001；")))

    def test_accidental_answer_in_blank(self):
        from validate_pack import validate_test
        blank = (Path(__file__).parent/"fixtures/sample-self-test.md").read_text(encoding="utf8")
        self.assertEqual(validate_test(PACK, blank), [])
        self.assertTrue(validate_test(PACK, blank+"\n **答案**: test"))
        self.assertTrue(validate_test(PACK, blank+PACK.split("背诵答案：")[1].splitlines()[0]))
