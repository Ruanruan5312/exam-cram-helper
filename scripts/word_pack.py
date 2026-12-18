"""Render the two validated Markdown files as editable Word documents."""
import argparse
import re
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, Mm, RGBColor


def render(src, dest, blank=False, label=None):
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(17)
    section.top_margin = section.bottom_margin = Mm(17)
    style = doc.styles["Normal"]
    style.font.name = "Microsoft YaHei"
    style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    style.font.size = Pt(11)
    style.paragraph_format.line_spacing = 1.18
    style.paragraph_format.space_after = Pt(2)
    section.footer.paragraphs[0].text = label or ("默写自测卷" if blank else "背诵白皮书")
    lines = src.read_text(encoding="utf-8-sig").splitlines()
    lines = [line.strip() for line in lines if line.strip()]
    active = None

    def space(title):
        if blank and title and "[Defer]" not in title:
            for _ in range(2 if "名词解释" in title else 5):
                p = doc.add_paragraph("＿" * 36)
                p.runs[0].font.color.rgb = RGBColor.from_string("9EAEB9")
                p.paragraph_format.space_after = Pt(1)

    for i, line in enumerate(lines):
        if line.startswith("> "):
            line = line[2:]
        if not line:
            continue
        item = line.startswith("[Q-")
        heading = line.startswith("#")
        if item or heading or (blank and line.startswith("结果：")):
            space(active)
            active = line if item else None
        if blank and line.startswith(("背诵答案：", "参考答案：", "答案：", "关键词：")):
            raise ValueError("answer in self-test")
        p = doc.add_paragraph()
        p.paragraph_format.keep_together = True
        if item or heading:
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_before = Pt(7)
        if item:
            priorities = {"Must":("必背","C00000"), "High":("重点","B54708"),
                          "Recognize":("眼熟","2469A3"), "Defer":("选背","666666")}
            match = re.match(r"^\[(Q-\d+)\]\s+\[(\w+)\]\s*(.*)", line)
            if match and match[2] in priorities:
                tag, color = priorities[match[2]]
                run = p.add_run("【" + tag + "】")
                run.bold = True
                run.font.color.rgb = RGBColor.from_string(color)
                if i+1 < len(lines) and lines[i+1].startswith("来源："):
                    ref = lines[i+1][3:].strip()
                    if len(ref) < 46:
                        tagrun = p.add_run("〔" + ref + "〕")
                        tagrun.font.size = Pt(9)
                        tagrun.font.color.rgb = RGBColor.from_string("7030A0")
                        lines[i+1] = ""
                title = re.sub(r"^【(?:必背|重点|眼熟|选背)】\s*", "", match[3])
                line = f"  {int(match[1][2:]):02}  {title}"
        line = line.removeprefix("背诵答案：")
        for part in re.split(r"(\*\*.*?\*\*)", line.lstrip("# ")):
            run = p.add_run(part.strip("*"))
            run.bold = heading or item or part.startswith("**")
            if heading or item:
                run.font.size = Pt(18 if line.startswith("# ") else 11 if item else 13)
                run.font.color.rgb = RGBColor.from_string("20242A" if item else "193951")
            if line.startswith("来源："):
                run.font.size = Pt(9)
                run.font.color.rgb = RGBColor.from_string("7030A0")
                p.paragraph_format.keep_with_next = True
    space(active)
    doc.save(dest)
    Document(dest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("pack", type=Path)
    cli.add_argument("test", type=Path, nargs="?")
    cli.add_argument("output", type=Path)
    cli.add_argument("--quick-only", action="store_true")
    cli.add_argument("--quick", type=Path)
    args = cli.parse_args()
    from validate_pack import validate, validate_test
    text = args.pack.read_text(encoding="utf-8-sig")
    errors = validate(text)
    if args.test:
        errors += validate_test(text, args.test.read_text(encoding="utf-8-sig"))
    if errors:
        cli.error(" / ".join(errors))
    args.output.mkdir(parents=True, exist_ok=True)
    if args.quick_only and (not args.quick or args.test):
        cli.error("use --quick-only with --quick and without a test")
    if not args.quick_only:
        render(args.pack, args.output / "01_背诵白皮书.docx")
    if args.test:
        render(args.test, args.output / "02_默写自测卷.docx", True)
    if args.quick:
        render(args.quick, args.output / "04_临考速记版.docx", label="临考速记版")
