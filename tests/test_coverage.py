import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from batches import scan, pending, save, units
from coverage_check import audit, status


class CoverageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"src"
        self.work = Path(temp.name)/"progress"
        self.work.mkdir()
        self.root.mkdir()

    def test_stress(self):
        for i in range(120):
            lines = [f"辅助内容 {i} " + "文字"*76 for _ in range(3)]
            lines[i%3] = f"重点掌握：核心概念{i}"
            (self.root/f"第{i:03}讲.md").write_text("\n".join(lines),encoding="utf8")
        first = scan(self.root,self.work,{},256)
        keys = list(pending(self.work,first))
        self.assertGreaterEqual(len(keys),240)
        questions = []
        def record(key):
            raw = (self.work/(key+".txt")).read_text(encoding="utf8")
            sid = key.split("-")[0]
            n = int(sid[1:])-1
            if "重点掌握" in raw:
                qid = f"Q-{n+1:03}"
                note = f"第{n//10}章|L{n%3+1}+0|核心概念{n}|{qid}"
                questions.append(f"[{qid}] [High] 解释概念{n}\n来源：{sid} L{n%3+1}\n背诵答案：概念{n}的答案")
            else:
                loc = raw.split("]",1)[0].split(" ",1)[1]
                note = f"第{n//10}章|{loc}|辅助内容{n}|排除:非考试背景"
            save(self.work/(key+".md"),note)
        for key in keys[:100]:
            record(key)
        (self.root/"000副本.md").write_bytes((self.root/"第000讲.md").read_bytes())
        second = scan(self.root,self.work,first,256)
        self.assertEqual(second["sources"][0]["duplicate_of"],"S001")
        self.assertEqual(list(pending(self.work,second)),keys[100:])
        for key in keys[100:]:
            record(key)
        self.assertEqual(len(questions),120)
        self.assertFalse(audit(self.work,second,"\n".join(questions),save))
        gaps = audit(self.work,second,"\n".join(questions[1:-1]),save)
        self.assertEqual(len(gaps),2)
        self.assertIn("核心概念119","\n".join(gaps))
        self.assertIn("核心概念0","\n".join(gaps))
        (self.root/"第041讲.md").write_text("考试重点：新内容",encoding="utf8")
        third = scan(self.root,self.work,second,256)
        self.assertEqual(len(list(pending(self.work,third))),1)
        self.assertTrue(audit(self.work,third,"\n".join(questions),save))
        self.assertNotIn("| 核心概念41 |",(self.work/"chapters.md").read_text(encoding="utf8"))

    def test_records_and_signal(self):
        (self.root/"a.md").write_text("第一章\n老师强调：原理",encoding="utf8")
        d = scan(self.root,self.work,{},8000)
        key, = pending(self.work,d)
        f = self.work/(key+".md")
        pack = "[Q-001] [Must] 原理\n来源：S002 p1\n背诵答案：内容"
        for placeholder in ["已读","完成","done","章|L1+0|已读|待定","章|p777|定义|待定"]:
            save(f,placeholder)
            self.assertEqual(list(pending(self.work,d)),[key])
        save(f,"章节|L1+0|标题|排除:目录")
        self.assertIn("老师强调","".join(audit(self.work,d,pack,save)))
        save(f,"章节|L2+0|原理|Q-001")
        self.assertTrue(audit(self.work,d,pack,save))
        save(f,"章节|L2+0|原理|合并:Q-001")
        self.assertTrue(audit(self.work,d,pack,save))  # S002 is missing
        self.assertFalse(audit(self.work,d,pack.replace("S002","S001"),save))

    def test_order(self):
        for name in ["a","作业","考试范围"]:
            (self.root/(name+".txt")).write_text(name,encoding="utf8")
        d=scan(self.root,self.work,{},8000)
        self.assertEqual([k[:4] for k in pending(self.work,d)],["S003","S002","S001"])

    def test_watermark(self):
        from reportlab.pdfgen.canvas import Canvas
        from PIL import Image
        f=self.root/"test.pdf"
        c=Canvas(str(f),pagesize=(500,500))
        c.drawInlineImage(Image.new("RGB",(600,600),"white"),0,0,500,500)
        watermark="school watermark for internal use only " * 2
        c.drawString(20,450,watermark)
        c.showPage()
        c.drawString(20,450,"ordinary text only")
        c.save()
        issues=[]
        with patch("local_ocr.recognize",return_value=watermark+"\n考试范围：第二章") as recognize:
            rows=list(units(f,issues,True))
            self.assertEqual(recognize.call_count,1)
            self.assertIn(("p1-OCR","考试范围：第二章"),rows)
        self.assertFalse(issues)
        list(units(f,issues,False))
        self.assertTrue(issues)

    def test_stale_question(self):
        f=self.root/"notes.txt"
        f.write_text("本期不含此章节",encoding="utf8")
        d=scan(self.root,self.work,{},8000)
        key,=pending(self.work,d)
        save(self.work/(key+".md"),"本章|L1+0|旧考点|排除:本期排除")
        gaps=audit(self.work,d,"[Q-001] [High] 旧题\n来源：S001 p1",save)
        self.assertIn("Q-001 对 S001","".join(gaps))

    def test_unreadable_file_does_not_stop_scan(self):
        (self.root/"a.txt").write_bytes(b"a")
        (self.root/"b.txt").write_bytes(b"b")
        with patch("build_source_manifest.sha256",side_effect=[PermissionError(), "b"*64]):
            data=scan(self.root,self.work,{},8000)
        self.assertEqual([r["status"] for r in data["sources"]],["blocked","extracted"])

    def test_index_and_merge(self):
        for name in ["a","b"]:
            (self.root/(name+".txt")).write_text(name,encoding="utf8")
        d=scan(self.root,self.work,{},8000)
        first,second=list(pending(self.work,d))
        save(self.work/(first+".md"),"本章|L1+0|定义|Q-001")
        save(self.work/(second+".md"),"本章|L1+0|重复定义|合并:Q-001")
        self.assertFalse(audit(self.work,d,"",save,index_only=True))
        self.assertIn("重复定义",(self.work/"chapters.md").read_text(encoding="utf8"))
        self.assertFalse(audit(self.work,d,"[Q-001] [High] 内容\n来源：S001 L1",save))

    def test_cli(self):
        import json
        from batches import main
        from contextlib import redirect_stdout
        from io import StringIO
        source=self.root/"课堂作业.txt"
        source.write_text("重点掌握：果实品质调控",encoding="utf8")
        pack=self.work/"draft.md"
        def run(action,*args):
            with patch.object(sys,"argv",["batches.py",action,str(self.work),*map(str,args)]), redirect_stdout(StringIO()):
                main()
        run("scan","--root",self.root)
        key=json.loads((self.work/"manifest.json").read_text(encoding="utf8"))["sources"][0]["chunks"][0]
        note=self.work/(key+".md")
        save(note,"栽培|L1+0|果实品质调控|待定")
        run("index")
        self.assertIn("果实品质调控",(self.work/"signals.md").read_text(encoding="utf8"))
        save(pack,"[Q-001] [Must] 果实品质调控\n来源：S001 L1\n背诵答案：合理套袋。")
        with self.assertRaises(SystemExit) as result:
            run("audit","--pack",pack)
        self.assertEqual(result.exception.code,1)
        self.assertIn("重点掌握",(self.work/"audit.md").read_text(encoding="utf8"))
        save(note,"栽培|L1+0|果实品质调控|Q-001")
        with self.assertRaises(SystemExit) as result:
            run("audit","--pack",pack)
        self.assertEqual(result.exception.code,0)

    def test_read_states(self):
        for row,missing,label in [
            ({"duplicate_of":"S001"},set(),"重复"),
            ({"chunks":[]},set(),"无法读取"),
            ({"chunks":["a"]},{"a"},"未处理"),
            ({"chunks":["a","b"]},{"a"},"部分处理"),
            ({"chunks":["a"],"issues":[]},set(),"已处理")]:
            self.assertEqual(status(row,missing),label)
