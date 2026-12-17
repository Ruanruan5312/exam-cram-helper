#!/usr/bin/env python3
"""Check structural invariants in an Exam Cram Helper Markdown pack."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


ITEM = re.compile(r"^\[(Q-\d{3,})\]\s+\[(Must|High|Recognize|Defer)\]", re.MULTILINE)
SOURCE_LINE = re.compile(r"^来源：[ \t]*(\S.*)$", re.MULTILINE)
SOURCE_ID = re.compile(r"\bS\d{2,}\b")


def validate(text: str, known_sources: set[str] | None = None) -> list[str]:
    errors: list[str] = []
    if len(re.findall(r"^\[Q-", text, re.MULTILINE)) != len(ITEM.findall(text)):
        errors.append("invalid item heading")
    items = ITEM.findall(text)
    ids = [item_id for item_id, _ in items]
    duplicates = sorted(k for k, count in Counter(ids).items() if count > 1)
    if not items:
        errors.append("no study items found; expected lines like [Q-001] [Must]")
    if duplicates:
        errors.append("duplicate item IDs: " + ", ".join(duplicates))

    starts = list(ITEM.finditer(text))
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else len(text)
        block = text[match.start():end]
        item_id, priority = match.groups()
        source = SOURCE_LINE.search(block)
        excluded = priority == "Defer" and "[范围外]" in block.splitlines()[0]
        if not block.splitlines()[0][match.end()-match.start():].strip():
            errors.append(f"{item_id}: missing question")
        if len(SOURCE_LINE.findall(block)) > 1:
            errors.append(f"{item_id}: combine sources on one line")
        if not excluded:
            answer = re.search(r"^背诵答案：[ \t]*(.*)$", block, re.MULTILINE)
            value = answer[1].strip(" _＿*。….-") if answer else ""
            if not value or value in {"待补", "待填写", "略", "TODO", "待核", "未填写"}:
                errors.append(f"{item_id}: missing answer")
        if not source:
            errors.append(f"{item_id}: {priority} item has no 来源 line")
        else:
            for entry in re.split("[；;]", source[1]):
                cite = re.fullmatch(r"(S\d{2,})[ \t]+(.+)", entry.strip())
                if not cite or cite[2].strip(" ._-…") in {"","待补","未知"}:
                    errors.append(f"{item_id}: missing source locator")
                    continue
                if known_sources is not None and cite[1] not in known_sources:
                    errors.append(f"{item_id}: unknown source ID {cite[1]}")
        if "几乎一定考" in block or "一定会考" in block:
            errors.append(f"{item_id}: unsupported certainty language")
    return errors


def validate_test(text, other):
    errors = []
    headings = re.compile(r"^\[Q-\d+\].*$", re.MULTILINE)
    if headings.findall(other) != headings.findall(text):
        errors.append("self-test headings differ from pack")
    if re.search(r"^[ \t>*#_-]*(背诵答案|参考答案|答案|关键词)[* \t]*[：:]", other, re.MULTILINE):
        errors.append("answer field in self-test")
    normalized = re.sub(r"[\s*]", "", other)
    for line in re.findall(r"^背诵答案：(.*)$", text, re.MULTILINE):
        answer = re.sub(r"[\s*]", "", line)
        if len(answer) >= 10 and answer in normalized:
            errors.append("full answer copied to self-test")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pack", type=Path)
    parser.add_argument("--self-test", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    text = args.pack.read_text(encoding="utf-8-sig")
    known_sources = None
    if args.manifest:
        payload = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
        known_sources = {row["source_id"] for row in payload.get("sources", []) if row.get("status") not in {"blocked","duplicate"}}
    errors = validate(text, known_sources)
    if args.self_test:
        other = args.self_test.read_text(encoding="utf-8-sig")
        errors += validate_test(text, other)
    if errors:
        for error in errors:
            print("ERROR:", error)
        return 1
    print("OK: pack structure passed deterministic checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
