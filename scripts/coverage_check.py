"""Review only the live manifest. Model-authored evidence, deterministic linkage."""
from collections import Counter
import re
from validate_pack import ITEM, SOURCE_LINE, SOURCE_ID

SIGNAL = re.compile(r"考试范围|必考|不考|重点掌握|老师强调|考试重点|不在考试范围|本章重点|考核要求")
PLACEHOLDER = re.compile(r"已读|完成|已完成|已处理|已阅读|已看|同上|略|无|待补|待定|待核|done|ok|todo|none", re.I)


def substantive(value):
    clean = re.sub(r"[\W_]+", "", value)
    return bool(clean and not PLACEHOLDER.fullmatch(clean))


def records(work, key, review=False):
    """One line per point. Re-read old free-form notes before accepting them."""
    note = work / (key + (".review.md" if review else ".md"))
    try:
        raw = (work / (key + ".txt")).read_text(encoding="utf-8-sig")
        visual = work / (key + ".visual.txt")
        if visual.exists():
            raw += "\n" + visual.read_text(encoding="utf-8-sig")
        text = note.read_text(encoding="utf-8-sig") if note.exists() else ""
    except (OSError, UnicodeError):
        return "", [], ["缺失或无法读取，重新扫描"]
    sid = key.split("-")[0]
    locs = set(re.findall(r"^\[" + sid + r" ([^\]]+)\]", raw, re.M))
    entries, problems = [], []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        fields = [x.strip() for x in line.split("|", 3)]
        if len(fields) != 4 or not substantive(fields[0]) or fields[1] not in locs or not substantive(fields[2]):
            problems.append(f"第{i}行缺少章节、有效定位或内容")
            continue
        chapter, loc, point, target = fields
        if not re.fullmatch(r"(?:合并:)?Q-\d{3,}|待定|待核", target) and not (
                target.startswith("排除:") and substantive(target[3:])):
            problems.append(f"第{i}行去向无效")
            continue
        entries.append((chapter, loc, point, target))
    if not entries and not problems:
        problems.append("未记")
    return raw, entries, problems


def status(row, missing):
    if "duplicate_of" in row:
        return "重复"
    if not row["chunks"]:
        return "无法读取"
    n = sum(k in missing for k in row["chunks"])
    if n == len(row["chunks"]):
        return "未处理"
    return "部分处理" if n or row["issues"] else "已处理"


def excerpt(raw, sid, loc):
    tag = f"[{sid} {loc}]"
    part = raw.partition(tag)[2].split("\n[" + sid + " ", 1)[0].strip()
    match = SIGNAL.search(part)
    start = max(0, match.start()-70) if match else 0
    return part[start:start+220].replace("\n", " ")


def audit(work, data, pack, save, index_only=False, review=False):
    heads = list(ITEM.finditer(pack))
    sources = {}
    for i, match in enumerate(heads):
        block = pack[match.start():heads[i+1].start() if i+1<len(heads) else len(pack)]
        line = SOURCE_LINE.search(block)
        sources[match[1]] = set(SOURCE_ID.findall(line[1])) if line else set()
    linked = set()
    gaps = list(data.get("transcript_warnings", []))
    ledger, signals = [], []
    missing = set()
    reviewed_rows = []
    for original in data["sources"]:
        row = original.copy()
        reviewed_rows.append(row)
        sid = row["source_id"]
        if "duplicate_of" in row:
            continue
        if not row["chunks"]:
            gaps.append(f"{sid} 无法读取 {row['relative_path']}")
        if review:
            checked = set()
            for key in row["chunks"]:
                visual = work / (key + ".visual.txt")
                if visual.exists():
                    for line in visual.read_text(encoding="utf-8-sig").splitlines():
                        m = re.fullmatch(r"\[" + sid + r" ((?:slide|p)\d+)\+0\]\s+(.+)", line)
                        if m and substantive(m[2]):
                            checked.add(m[1])
            row["issues"] = [x for x in row["issues"] if not (
                x.split(" ")[0] in checked and x.endswith((" check visual content", " image content not checked (--no-ocr)")))]
        for issue in row["issues"]:
            gaps.append(f"{sid} 待核 {issue}")
        for key in row["chunks"]:
            raw, entries, errors = records(work, key)
            if review:
                _, second, problems = records(work, key, review=True)
                if problems or second == entries:
                    missing.add(key)
                    gaps.append(f"{key} 缺少独立复核或复核无效：{'，'.join(problems[:3])}")
                else:
                    entries.extend(second)
            if errors:
                missing.add(key)
                gaps.append(f"{key} {'；'.join(errors[:3])} | {raw[:150]}")
            loc = ""
            for line in raw.splitlines():
                marker = re.match(r"^\[" + sid + r" ([^\]]+)\]", line)
                if marker:
                    loc = marker[1]
                hint = SIGNAL.search(line)
                if hint and "〔样式线索" not in line:
                    message = f"{key} {loc} | {line[max(0,hint.start()-50):hint.end()+100]}"
                    signals.append(message)
                    if loc not in {e[1] for e in entries}:
                        gaps.append("需回看提示所在位置 " + message)
            for chapter, loc, point, dest in entries:
                ledger.append((chapter, sid, loc, point, dest, key))
                if index_only or dest.startswith("排除:"):
                    continue
                qid = dest.split(":")[-1]
                if qid in sources and sid in sources[qid]:
                    linked.add((qid,sid))
                if qid not in sources or (not dest.startswith("合并:") and sid not in sources[qid]):
                    gaps.append(f"{key} {loc} {point} → {dest} 去向待核 | {excerpt(raw,sid,loc)}")
    if not index_only and heads and not any(linked):
        gaps.append("没有题目与当前分片相连")
    if not ledger:
        gaps.append("没有可核对的阅读记录")
    if not index_only:
        for qid, ids in sources.items():
            for sid in ids:
                if (qid, sid) not in linked:
                    gaps.append(f"{qid} 对 {sid} 的引用没有当前分片记录，请回查原题和现有来源")
    if not heads and not index_only:
        gaps.append("白皮书没有题目")
    labels = Counter(status(r,missing) for r in reviewed_rows)
    summary = " · ".join(f"{s} {labels[s]}" for s in ("已处理","部分处理","未处理","重复","无法读取"))
    save(work / "chapters.md", "\n".join(" | ".join(x) for x in sorted(ledger)))
    save(work / "signals.md", "\n".join(signals))
    save(work / ("reading.md" if index_only else "audit.md"), "\n".join([summary, f"待核 {len(gaps)} 项。需另核对语义和原文提示。", *gaps]))
    return gaps
