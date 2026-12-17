"""Offline keyword search in current chunks. Does not mark a chunk as read."""
import argparse
import json
from pathlib import Path
import re


def search(work, terms, limit=10, radius=100):
    data = json.loads((work / "manifest.json").read_text(encoding="utf8"))
    words = list(dict.fromkeys(t.strip().casefold() for t in terms if t.strip()))
    if not words or not 1 <= limit <= 100 or not 10 <= radius <= 500:
        raise ValueError("use keywords, limit 1–100 and radius 10–500")
    hits = []
    for r in data["sources"]:
        for key in r["chunks"]:
            if not re.fullmatch(r"S\d+-[a-f0-9]{16}-T?[a-f0-9]{20}",key):
                raise ValueError("bad chunk ID")
            lines = (work/(key+".txt")).read_text(encoding="utf8").splitlines()
            loc = ""
            for i,line in enumerate(lines):
                found = re.match(r"^\[(S\d+ [^\]]+)\]",line)
                if found:
                    loc = found[1]
                    line = line[found.end():]
                if "〔样式线索，不计重复〕" in line:
                    continue
                lower = line.casefold()
                matches = [lower.index(w) for w in words if w in lower]
                if not matches:
                    continue
                start = max(0,min(matches)-radius)
                excerpt = line[start:start+radius*2+max(map(len,words))]
                hits.append((len(matches),loc,key,i,excerpt))
    hits.sort(key=lambda h:-h[0])
    return len(hits), hits[:limit]


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("terms",nargs="+")
    p.add_argument("--limit",type=int,default=10)
    p.add_argument("--radius",type=int,default=100)
    a=p.parse_args()
    total, hits=search(a.work,a.terms,a.limit,a.radius)
    print(f"匹配 {total} 行，显示 {len(hits)} 行。关键词命中不等于已读或考试重点。")
    for _,loc,key,i,s in hits:
        print(f"{loc} | {key}.txt #{i+1}\n{s}")
