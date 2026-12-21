#!/usr/bin/env python3
"""Create a reproducible SHA-256 manifest for a mod workspace.

This utility is project-independent. It does not read, extract, or ship game
assets.  Pass one or more directories and write the resulting JSON manifest to
stdout or to ``--output``.  Files are read in bounded chunks so large textures
do not need to be loaded into memory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

CHUNK_SIZE = 1024 * 1024


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            h.update(chunk)
    return h.hexdigest()


def manifest(roots: list[Path]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for index, root in enumerate(roots):
        root = root.resolve()
        if not root.is_dir():
            raise ValueError(f"not a directory: {root}")
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            stat = path.stat()
            rows.append({
                "root": index,
                "path": path.relative_to(root).as_posix(),
                "bytes": stat.st_size,
                "sha256": digest(path),
            })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="+", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(manifest(args.root), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8", newline="\n")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
