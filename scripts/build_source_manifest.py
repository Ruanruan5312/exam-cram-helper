#!/usr/bin/env python3
"""Build a deterministic inventory of study-source files without parsing content."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


SUPPORTED = {
    ".doc", ".docx", ".pdf", ".ppt", ".pptx", ".txt", ".md",
    ".csv", ".xlsx", ".xls", ".png", ".jpg", ".jpeg", ".wav",
    ".mp3", ".m4a", ".mp4", ".mov",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(root: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    candidates = sorted(
        (p for p in root.rglob("*") if p.is_file() and not p.is_symlink() and not p.name.startswith("~$")
         and not any(x.startswith(".") for x in p.relative_to(root).parts)
         and not any(getattr(parent, "is_junction", lambda: False)() for parent in p.parents)),
        key=lambda p: p.relative_to(root).as_posix().casefold(),
    )
    for index, path in enumerate(candidates, start=1):
        suffix = path.suffix.lower()
        try:
            size, digest = path.stat().st_size, sha256(path)
        except OSError as exc:
            rows.append(dict(source_id=f"S{index:03d}", relative_path=path.relative_to(root).as_posix(),
                             extension=suffix, sha256=None, status="blocked", read_error=type(exc).__name__))
            continue
        rows.append(
            {
                "source_id": f"S{index:03d}",
                "relative_path": path.relative_to(root).as_posix(),
                "extension": suffix,
                "supported_candidate": suffix in SUPPORTED,
                "size_bytes": size,
                "sha256": digest,
                "status": "pending",
                "source_type": "unknown",
                "course_relation": "unknown",
                "coverage": None,
                "quality": None,
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        parser.error(f"not a directory: {root}")
    payload = {"root_label": root.name, "sources": build(root)}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
