"""Render one checked outline as standalone interactive HTML and/or printable PDF."""
import argparse
import json
from html import escape
from pathlib import Path


def render(data, dest, fmt):
    title, root, branches = data["title"], data["question"], data["branches"]
    if not title or not root or not branches:
        raise ValueError("empty framework")
    for branch in branches:
        if not branch["steps"] or not branch["source"] or not branch["name"]:
            raise ValueError("branch needs name, steps and source")
    dest.mkdir(parents=True, exist_ok=True)
    base = dest / "03_知识框架图"
    if fmt in ("html", "both"):
        page = Path(__file__).with_name("map.html").read_text(encoding="utf8")
        page += "<title>"+escape(title)+"</title><main><header>知识框架　/　"+str(len(branches))+" 个分支</header><h1>"+escape(title)+"</h1>"
        page += '<div class="root">'+escape(root)+'</div><section>'
        for i, b in enumerate(branches,1):
            relation = b.get("relation", "parallel")
            kind = "chain" if relation in ("sequence","cause") else "parallel"
            page += f"<details class='{kind}' open><summary><b>{i:02}</b>{escape(b['name'])}</summary><ol>"
            page += "".join("<li>"+escape(step)+"</li>" for step in b["steps"])
            page += "</ol><small>"+escape(b["source"])+"</small></details>"
        page += "</section></main></html>"
        base.with_suffix(".html").write_text(page+"</html>", encoding="utf-8")
    if fmt in ("pdf", "both"):
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Paragraph, KeepTogether, Table, TableStyle, Spacer
        from reportlab.lib import colors
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        def line(text, size=12, color="#193951", gap=5):
            style = ParagraphStyle("line", fontName="STSong-Light", wordWrap="CJK",
                                   fontSize=size, leading=size*1.55, textColor=color, spaceAfter=gap)
            return Paragraph(escape(text),style)
        def band(text, fill, size=12, fg="#193951"):
            cell = Table([[line(text,size,fg,0)]], colWidths=[480])
            cell.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.HexColor(fill)),
                                      ("LEFTPADDING",(0,0),(-1,-1),12),
                                      ("TOPPADDING",(0,0),(-1,-1),6),
                                      ("BOTTOMPADDING",(0,0),(-1,-1),6)]))
            return cell
        story = [line(title,21), band(root,"#193951",14,"#FFFFFF"),Spacer(1,16)]
        for i,b in enumerate(branches,1):
            color, bg = [("#106357","#E5F4EF"),("#24538A","#E8F1FD"),("#874827","#F9EFE3")][(i-1)%3]
            group = [band(f"{i:02}  {b['name']}",color,14,"#FFFFFF")]
            for n, step in enumerate(b["steps"],1):
                if n > 1 and b.get("relation") in ("sequence","cause"):
                    group.append(line("    ↓",12,color,0))
                if b.get("relation") not in ("sequence","cause"):
                    group.append(Spacer(1,3))
                    step = "·  " + step
                group.append(band(step,bg))
            group.append(line(b["source"],10,"#535171",17))
            story.append(KeepTogether(group))
        SimpleDocTemplate(str(base.with_suffix(".pdf")), pagesize=A4, title=title,
                          topMargin=45,bottomMargin=45,leftMargin=48,rightMargin=48).build(story)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("outline",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--format",choices=["html","pdf","both"],required=True)
    args = cli.parse_args()
    render(json.loads(args.outline.read_text(encoding="utf-8-sig")),args.output,args.format)
