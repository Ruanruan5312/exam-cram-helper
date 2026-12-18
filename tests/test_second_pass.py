from pathlib import Path
import unittest, tempfile, sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from coverage_check import audit
from batches import save
from word_pack import render
from docx import Document

class ReviewTest(unittest.TestCase):
    def test_second_pass(self):
        with tempfile.TemporaryDirectory() as d:
            w=Path(d)
            key='S001-aa-bb'
            row=dict(source_id='S001', chunks=[key], issues=['p2 image content not checked (--no-ocr)'])
            save(w/(key+'.txt'),'[S001 p1+0] 技术定义')
            note='第一章|p1+0|技术的定义和用途|Q-001'
            save(w/(key+'.md'),note)
            pack='[Q-001] [Must] 技术定义\n来源：S001 p1'
            def check(t):
                return audit(w,dict(sources=[row]),t,save,review=True)
            self.assertTrue(check(pack))
            save(w/(key+'.visual.txt'),'[S001 p2+0] 图示优势有节水和节肥')
            review=w/(key+'.review.md')
            save(review,note)
            self.assertTrue(check(pack))
            save(review,'第一章|p2+0|优势有节水和节肥|Q-002')
            self.assertTrue(check(pack))
            self.assertFalse(check(pack+'\n[Q-002] [High] 优势\n来源：S001 p2'))
            self.assertTrue(row['issues'])
    def test_colored_doc(self):
        with tempfile.TemporaryDirectory() as d:
            w=Path(d)
            save(w/'a.md','[Q-001] [Must]【重点】定义\n来源：S001 p1\n背诵答案：示例')
            render(w/'a.md',w/'a.docx')
            p=Document(w/'a.docx').paragraphs[0]
            self.assertEqual(str(p.runs[0].font.color.rgb),'C00000')
            self.assertIn('必背',p.text)
            self.assertNotIn('重点',p.text)
            self.assertNotIn('Q-',p.text)
