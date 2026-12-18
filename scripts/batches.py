"""Local, resumable text extraction. One writer per course."""
import argparse
import json
import hashlib
from pathlib import Path
from build_source_manifest import build
from coverage_check import records, audit, status


def flatten(shapes):
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from flatten(shape.shapes)
        else:
            yield shape


def units(path, issues, ocr):
    ext = path.suffix.lower()
    if ext in (".txt", ".md", ".csv"):
        with path.open(encoding="utf-8-sig") as f:
            for i, line in enumerate(f, 1):
                yield f"L{i}", line
    elif ext in (".jpg", ".png", ".jpeg", ".bmp", ".webp") and ocr:
        from local_ocr import read_image
        yield "image-OCR", read_image(path)
    elif ext == ".pdf":
        from pdf_pages import pages
        yield from pages(path, issues, ocr)
    elif ext == ".pptx":
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        from io import BytesIO
        seen_images = {}
        for i, slide in enumerate(Presentation(str(path)).slides, 1):
            parts = []
            title = slide.shapes.title
            for shape in flatten(slide.shapes):
                if shape.has_table:
                    parts.extend(" | ".join(c.text for c in row.cells) for row in shape.table.rows)
                elif shape.has_text_frame:
                    if not shape.text.strip():
                        continue
                    if title is not None and shape.shape_id == title.shape_id:
                        parts.append("〔标题〕" + shape.text)
                        continue
                    for para in shape.text_frame.paragraphs:
                        if not para.text.strip():
                            continue
                        marked = []
                        for run in para.runs:
                            if run.font.bold and run.text.strip():
                                marked.append("加粗:" + run.text)
                            color = run.font.color
                            if str(color.type).startswith("RGB") and run.text.strip():
                                marked.append(str(color.rgb) + ":" + run.text)
                        parts.append(para.text)
                        if marked:
                            parts.append("〔样式线索，不计重复〕" + " / ".join(marked))
                elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE and ocr:
                    loc = f"slide{i}.img{shape.shape_id}"
                    try:
                        from PIL import Image
                        from local_ocr import recognize
                        image = shape.image
                        crop = (shape.crop_left, shape.crop_top, shape.crop_right, shape.crop_bottom)
                        identity = (image.sha1, crop)
                        if identity in seen_images:
                            parts.append("〔重复图片，见 " + seen_images[identity] + "〕")
                            continue
                        with Image.open(BytesIO(image.blob)) as im:
                            if any(crop):
                                left, top, right, bottom = crop
                                im = im.crop((max(0, round(im.width*left)), max(0, round(im.height*top)),
                                              min(im.width, round(im.width*(1-right))),
                                              min(im.height, round(im.height*(1-bottom)))))
                            recovered = recognize(im)
                        seen_images[identity] = loc
                        yield loc + "-OCR", recovered
                        if any((shape.crop_left,shape.crop_right,shape.crop_top,shape.crop_bottom)):
                            issues.append(loc + " cropped; verify visible text")
                    except Exception as exc:
                        issues.append(loc + " OCR failed: " + str(exc)[:110])
                elif shape.shape_type in (6, 13, 3, 24, 11):
                    issues.append(f"slide{i} check visual content")
            if slide.has_notes_slide:
                notes = slide.notes_slide.notes_text_frame
                if notes and notes.text.strip():
                    parts.append("〔演讲者备注〕" + notes.text)
            if parts or not any(loc.startswith(f"slide{i}.") for loc in seen_images.values()):
                yield f"slide{i}", "\n".join(parts)
    elif ext == ".docx":
        from docx import Document
        from docx.text.paragraph import Paragraph
        for i, block in enumerate(Document(str(path)).iter_inner_content(), 1):
            if isinstance(block, Paragraph):
                yield f"block{i}", block.text
            else:
                for j, row in enumerate(block.rows, 1):
                    yield f"block{i}.row{j}", " | ".join(c.text for c in row.cells)
    else:
        raise ValueError("manual review required")


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def scan(root, work, old, limit, ocr=True):
    token = hashlib.sha256(str(root.resolve()).encode()).hexdigest()
    if old and old.get("course") != token:
        raise ValueError("different source directory, use a new work directory")
    ids = dict(old.get("ids", {}))
    seen = {}
    previous = {r["relative_path"]: r for r in old.get("sources", [])}
    rows = build(root)
    # Keep the original stable when a new copy sorts ahead of it.
    rows.sort(key=lambda r: 0 if r["sha256"] and previous.get(r["relative_path"], {}).get("sha256") == r["sha256"]
              and "duplicate_of" not in previous[r["relative_path"]] else 1)
    for r in rows:
        name = r["relative_path"]
        sid = ids.setdefault(name, f"S{len(ids)+1:03d}")
        r.update(source_id=sid, chunks=[], issues=[])
        digest = r["sha256"]
        if not digest:
            r["issues"].append(r["read_error"])
            continue
        if digest in seen:
            r.update(status="duplicate", duplicate_of=seen[digest])
            continue
        seen[digest] = sid
        prior = previous.get(name)
        settings = [limit, ocr, 4 if r["extension"] == ".pdf" else 3]
        if (prior and not prior.get("transcripts") and prior["sha256"] == digest and prior.get("settings") == settings
                and prior["status"] == "extracted"
                and all((work / (k + ".txt")).exists() for k in prior["chunks"])):
            r.update(prior)
            continue
        r["settings"] = settings
        buf = ""
        r.update(ocr_units=0, chars=0)
        def flush():
            key = sid + "-" + digest[:16] + "-" + hashlib.sha256(buf.encode()).hexdigest()[:20]
            save(work / (key + ".txt"), buf)
            r["chunks"].append(key)

        try:
            for loc, raw in units(root / name, r["issues"], ocr):
                s = raw.strip()
                if loc.endswith("-OCR"):
                    r["ocr_units"] += 1
                    if "[待核]" in s:
                        r["issues"].append(loc + " low confidence")
                r["chars"] += len(s)
                if not s:
                    if loc.startswith(("p", "slide")):
                        r["issues"].append(loc + " empty / check image")
                    continue
                for pos in range(0, len(s), limit-80):
                    part = f"[{sid} {loc}+{pos}] {s[pos:pos+limit-80]}\n"
                    if buf and len(buf)+len(part) > limit:
                        flush()
                        buf = ""
                    buf += part
        except Exception as e:
            r["issues"].append(type(e).__name__ + ": " + str(e)[:180])
        if buf:
            flush()
        if not r["chunks"]:
            r["issues"].append("no text")
        r["status"] = "extracted" if not r["issues"] else "partial" if buf else "blocked"
    rows.sort(key=lambda r: r["relative_path"].casefold())
    result = dict(course=token, root_label=root.name, ids=ids, sources=rows)
    from transcripts import attach
    attach(work, result, limit, save, old)
    save(work / "manifest.json", json.dumps(result, ensure_ascii=False, indent=2))
    return result


def pending(work, data):
    signals = ("考试范围", "考纲", "老师提醒", "考试通知", "题型", "划重点", "scope", "syllabus")
    def rank(row):
        name = row["relative_path"].casefold()
        if any(word in name for word in signals):
            return 0
        return 1 if any(w in name for w in ("真题","试卷","作业","往年","past paper","assignment")) else 2

    for r in sorted(data["sources"], key=rank):
        for key in r["chunks"]:
            if records(work, key)[2]:
                yield key


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["scan", "next", "status", "index", "audit"])
    p.add_argument("work", type=Path)
    p.add_argument("--pack", type=Path)
    p.add_argument("--root", type=Path)
    p.add_argument("--limit", type=int, default=8000)
    p.add_argument("--no-ocr", action="store_true")
    p.add_argument("--review", action="store_true", help="require independent per-chunk review at audit")
    a = p.parse_args()
    work = a.work.resolve()
    index = work / "manifest.json"
    data = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    if a.action == "scan":
        if not a.root or not a.root.is_dir() or a.limit < 256:
            p.error("provide --root DIRECTORY and --limit >= 256")
        root = a.root.resolve()
        if work.is_relative_to(root) or root.is_relative_to(work):
            p.error("use separate sibling directories")
        if work.exists() and not data and any(p.name not in {"brief.md", "转写"} for p in work.iterdir()):
            p.error("use an empty work directory")
        work.mkdir(parents=True, exist_ok=True)
        data = scan(root, work, data, a.limit, not a.no_ocr)
    if "ids" not in data:
        p.error("scan first")
    for warning in data.get("transcript_warnings", []):
        print("WARNING", warning)
    key = next(pending(work,data),None) if a.action == "next" else None
    if key:
        print(key)
        raw, _, problems = records(work, key)
        print(" / ".join(problems[:3]))
        print(raw)
        return
    todo = list(pending(work, data))
    rows = data["sources"]
    report = ["# 资料处理进度", "", "已处理仅表示记录有效，题目去向另见 audit.md。", ""]
    report += ["- 待处理转写：" + v for v in data.get("transcript_warnings", [])]
    missing = set(todo)
    for r in rows:
        count = len(r["chunks"])
        unread = sum(k in missing for k in r["chunks"])
        label = ("与 " + r["duplicate_of"] + " 重复" if "duplicate_of" in r
                 else "未提取到文字" if not count else f"已记 {count-unread}/{count} 片")
        report.append(f"- {status(r,missing)} · {r['source_id']} {r['relative_path']} · {label}")
        if r.get("transcripts"):
            report.append("  - 转写：" + "、".join(r["transcripts"]))
        if r["issues"]:
            report.append("  - 待核：" + " / ".join(r["issues"][:8]))
            if len(r["issues"]) > 8:
                report.append(f"  - 共 {len(r['issues'])} 项，详见 manifest.json")
    save(work / "coverage.md", "\n".join(report))
    if a.action == "index":
        gaps = audit(work, data, "", save, index_only=True)
        print("reading gaps",len(gaps),"see reading.md, chapters.md and signals.md")
    if a.action == "audit":
        if not a.pack:
            p.error("audit requires --pack PACK.md")
        gaps = audit(work, data, a.pack.read_text(encoding="utf-8-sig"), save, review=a.review)
        print("gaps", len(gaps), "see audit.md, chapters.md and signals.md")
        raise SystemExit(1 if gaps else 0)
    print("transcripts", sum(len(r.get("transcripts", [])) for r in rows), "text_chars", sum(r.get("chars", 0) for r in rows),
          "ocr_units", sum(r.get("ocr_units", 0) for r in rows),
          "files", len(rows), "chunks", sum(len(r["chunks"]) for r in rows),
          "pending", len(todo), "duplicates", sum("duplicate_of" in r for r in rows),
          "files_with_issues", sum(bool(r["issues"]) for r in rows))


if __name__ == "__main__":
    main()
