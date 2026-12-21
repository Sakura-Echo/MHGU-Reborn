"""Assemble three owned texture charts in the Ice Glavenus UV layout."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from PIL import Image
from prepare import CHARTS


def atlas(inputs, width=4096, height=4096, normal=False):
    if width not in (512, 1024, 2048, 4096) or height not in (512, 1024, 2048, 4096):
        raise ValueError("Choose 512, 1024, 2048 or 4096")
    out = np.empty((height, width, 4), dtype=np.uint8)
    out[:] = [128, 128, 0, 255] if normal else [31, 28, 33, 16]
    gx, gy = width // 256, height // 256
    for key, (x, y, n) in CHARTS.items():
        left, top = x * width // 4096 - gx, y * height // 4096 - gy
        size = (n * width // 4096, n * height // 4096)
        # Independent channel resampling avoids treating a material mask as transparency.
        channels = inputs[key].convert("RGBA").split()
        a = np.stack(
            [np.asarray(c.resize(size, Image.Resampling.LANCZOS)) for c in channels],
            axis=2,
        )
        if normal:
            xy = a[:, :, :2].astype(np.float32) - 127.5
            length = np.linalg.norm(xy, axis=2, keepdims=True)
            a[:, :, :2] = np.rint(
                xy * np.minimum(1, 126 / np.maximum(1, length)) + 127.5
            )
        a = np.pad(a, ((gy, gy), (gx, gx), (0, 0)), mode="edge")
        out[top : top + a.shape[0], left : left + a.shape[1]] = a
    return Image.fromarray(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in CHARTS:
        p.add_argument(key, type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--normal", action="store_true")
    p.add_argument("--width", type=int, default=4096)
    p.add_argument("--height", type=int, default=4096)
    a = p.parse_args()
    inputs = {key: Image.open(getattr(a, key)) for key in CHARTS}
    result = atlas(inputs, a.width, a.height, a.normal)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("xb") as f:
        result.save(f, format="PNG")
