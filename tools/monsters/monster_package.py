#!/usr/bin/env python3
"""Validate and inventory a redistributable monster mod package."""

from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from typing import Any

REQUIRED = ("model", "textures", "materials", "skeleton")


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_metadata(package: Path) -> dict[str, Any]:
    metadata = package / "monster.json"
    if not metadata.is_file():
        raise ValueError(f"missing {metadata.name}")
    value = json.loads(metadata.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("monster.json must contain an object")
    return value


def inventory(package: Path) -> dict[str, Any]:
    package = package.resolve()
    meta = load_metadata(package)
    missing = [key for key in REQUIRED if not meta.get(key)]
    rows = []
    for path in sorted(p for p in package.rglob("*") if p.is_file()):
        if path.name != "monster.json":
            rows.append(
                {
                    "path": path.relative_to(package).as_posix(),
                    "bytes": path.stat().st_size,
                    "sha256": digest(path),
                }
            )
    return {
        "schema": "mhgu-reborn/monster-package-v1",
        "id": meta.get("id"),
        "display_name": meta.get("display_name"),
        "source": meta.get("source", "unspecified"),
        "license": meta.get("license", "unspecified"),
        "quality": meta.get("quality", "unreviewed"),
        "missing_components": missing,
        "ready_for_review": not missing and bool(meta.get("id")),
        "files": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(inventory(args.package), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as out:
            out.write(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
