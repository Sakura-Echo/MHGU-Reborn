"""Stage one validated replacement archive in the Ice 23 partial overlay layout."""
import argparse
import hashlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from partial_arc import read, verify


def stage(root, original, patch, output):
    root = root.resolve(strict=True)
    original = original.resolve(strict=True)
    if root.name.lower() != "nativenx" or original.suffix.lower() != ".arc":
        raise ValueError("Select the nativeNX root and an original .arc below arc/")
    relative = original.relative_to(root)
    if relative.parts[0].lower() != "arc" or len(relative.parts) < 2:
        raise ValueError("Expected an original archive under nativeNX/arc")
    if output.resolve().is_relative_to(root):
        raise ValueError("Choose an output folder outside nativeNX")
    base, delta = read(original), read(patch)
    verify(base, delta)
    payload = patch.read_bytes()
    name = "Reborn-" + hashlib.sha256(payload).hexdigest()[:16]
    folder = output / name
    folder.mkdir(parents=True, exist_ok=False)
    dest = folder / "romfs" / "nativeNX" / "partial" / name / relative
    dest.parent.mkdir(parents=True)
    with dest.open("xb") as f:
        f.write(payload)
    if read(dest) != delta:
        raise ValueError("Staged data mismatch. Do not deploy.")
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("native_root", "original", "patch", "output"):
        parser.add_argument(key, type=Path)
    a = parser.parse_args()
    print(stage(a.native_root, a.original, a.patch, a.output))
