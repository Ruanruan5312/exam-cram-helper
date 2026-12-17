"""Generate an optional offline practice page or a targeted Markdown review."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from validate_pack import ITEM, SOURCE_LINE, validate

LEVELS = ["不会", "不完整", "会但慢", "熟练"]
PRIORITY = {"Must":"必背", "High":"重点", "Recognize":"眼熟"}


def cards(text):
    errors = validate(text)
    if errors:
        raise ValueError(" / ".join(errors))
    rows = []
    starts = list(ITEM.finditer(text))
    for i, match in enumerate(starts):
        qid, rank = match.groups()
        if rank == "Defer":
            continue
        end = starts[i+1].start() if i+1 < len(starts) else len(text)
        body = text[match.end():end].strip()
        question = body.splitlines()[0]
        answer = re.split(r"(?m)^#{1,6} ", body.split("背诵答案：", 1)[1])[0].strip()
        source = SOURCE_LINE.search(body)[1]
        key = sha256((qid + "\n" + question + "\n" + answer + "\n" + source).encode()).hexdigest()
        rows.append(dict(id=qid, rank=PRIORITY[rank], question=question,
                         answer=answer, source=source, key=key))
    if not rows:
        raise ValueError("no in-scope questions")
    return rows


def page(rows):
    payload = json.dumps(rows, ensure_ascii=False).replace("<", r"\u003c")
    return Path(__file__).with_name("recall.html").read_text(encoding="utf8").replace("__CARDS__", payload)


def review(rows, state, minutes):
    if not isinstance(state, dict) or minutes <= 0:
        raise ValueError("check feedback or time")
    if state.keys() - {c["key"] for c in rows}:
        raise ValueError("feedback differs from this pack; verify version")
    if not state or any(type(x) != int or x not in range(4) for x in state.values()):
        raise ValueError("no valid ratings")
    queue = []
    for c in rows:
        grade = state.get(c["key"])
        if grade == 3:
            continue
        priority = list(PRIORITY.values()).index(c["rank"])
        cost = max(1, (len(c["answer"])+49)//50)
        urgency = {0:0, 1:1, 2:3, None:2}[grade] + priority
        queue.append((urgency, priority, c["id"], grade, cost, c))
    left = minutes
    output = []
    pending = []
    for _, _, qid, grade, cost, c in sorted(queue):
        if cost > left and output:
            pending.append(qid)
            continue
        label = "未测" if grade is None else LEVELS[grade]
        output.append(f"## {qid} · {label} · 约 {min(cost,left)} 分钟\n\n{c['question']}\n\n{c['answer']}\n\n来源：{c['source']}")
        left -= min(cost, left)
    header = f"# 最后一轮 · {minutes} 分钟\n\n先遮住答案复述，再核对遗漏。按每 50 字约 1 分钟粗估，长题时间不足时只复述骨架。"
    if not output:
        return header + "\n\n本轮所有题已自评熟练。"
    if pending:
        output.append("## 时间不足，留到下一轮\n\n" + "、".join(pending))
    elif left:
        output.append(f"剩余 {left} 分钟可用于再测。")
    return "\n\n".join([header]+output)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("pack", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--ratings", type=Path)
    p.add_argument("--minutes", type=int, default=15)
    a = p.parse_args()
    rows = cards(a.pack.read_text(encoding="utf-8-sig"))
    if a.ratings:
        content = review(rows, json.loads(a.ratings.read_text(encoding="utf-8-sig")), a.minutes)
    else:
        content = page(rows)
    a.output.write_text(content, encoding="utf8")
