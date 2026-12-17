"""Attach derivative notes to original IDs; never count them as new sources."""
import hashlib
import re
from pathlib import Path


def attach(work, data, limit, save, previous):
    folder = work / "转写"
    if not folder.is_dir():
        return
    rows = {r["source_id"]: r for r in data["sources"]}
    warnings = data["transcript_warnings"] = []
    bindings = data["bindings"] = dict(previous.get("bindings", {}))
    if folder.is_symlink() or folder.resolve().parent != work.resolve():
        warnings.append("unsafe transcript directory")
        return
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() not in (".txt", ".md"):
            continue
        match = re.match(r"^(S\d{3,})(?:[-_].+)?$", f.stem)
        row = rows.get(match[1]) if match else None
        if not row or not row["sha256"] or f.is_symlink() or not f.is_file() or "duplicate_of" in row:
            warnings.append(f.name + ": check original source ID")
            continue
        try:
            text = f.read_text(encoding="utf-8-sig").strip()
        except (OSError, UnicodeError):
            warnings.append(f.name + ": unreadable")
            continue
        digest = row["sha256"]
        header = re.search(r"SHA256\s+([a-fA-F0-9]{64})", text.split("\n",1)[0])
        bound = header[1].lower() if header else bindings.get(f.name)
        old = previous.get("sources", [])
        prior = next((x for x in old if x["source_id"] == match[1]), None)
        if not text or (bound and bound != digest) or (not bound and (not prior or prior["sha256"] != digest)):
            warnings.append(f.name + ": empty, unconfirmed or stale transcript")
            continue
        bindings[f.name] = digest
        row.setdefault("transcripts", []).append(f.name)
        if row["status"] == "blocked":
            row["status"] = "partial"
        width = limit - 100
        for pos in range(0, len(text), width):
            chunk = f"[{match[1]} 转写 {f.stem[:40]}+{pos} 待核]\n{text[pos:pos+width]}"
            tag = hashlib.sha256((f.name + "\n" + chunk).encode()).hexdigest()[:20]
            key = match[1] + "-" + digest[:16] + "-T" + tag
            save(work / (key + ".txt"), chunk)
            row["chunks"].append(key)
            row["chars"] += len(text[pos:pos+width])
