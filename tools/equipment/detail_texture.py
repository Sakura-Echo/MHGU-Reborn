"""Create a conservative material-detail candidate from an owned PNG.

This is intentionally game-independent. It never reads ARC files and never
changes the source image. The output is a PNG candidate for later binding in a
separate, locally-owned mod build.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
from PIL import Image

KINDS = ("metal", "leather", "cloth", "wood", "normal", "plain")


def enhance(image: Image.Image, kind: str = "plain", scale: int = 2) -> Image.Image:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    if scale < 1 or scale > 4:
        raise ValueError("scale must be between 1 and 4")
    rgba = image.convert("RGBA")
    w, h = rgba.size
    out_w, out_h = w * scale, h * scale
    base = np.asarray(
        rgba.resize((out_w, out_h), Image.Resampling.BICUBIC), dtype=np.float32
    )
    yy, xx = np.mgrid[0:out_h, 0:out_w].astype(np.float32)
    # Signals are deliberately restrained so original colours remain dominant.
    if kind == "metal":
        grain = np.sin(xx * 0.085 + np.sin(yy * 0.011)) * 2.7
        edge = np.abs(np.sin(xx * 0.025) * np.cos(yy * 0.019)) * 2.2
        base[..., :3] += grain[..., None] + edge[..., None]
    elif kind == "leather":
        grain = np.sin(xx * 0.055 + 1.3 * np.sin(yy * 0.009)) * 3.2
        pores = np.sin(xx * 0.31 + yy * 0.23) * np.sin(xx * 0.067 - yy * 0.051)
        base[..., :3] += grain[..., None] + pores[..., None] * 1.5
    elif kind == "cloth":
        weave = (np.sin(xx * 0.31) + np.sin(yy * 0.31)) * 1.4
        base[..., :3] += weave[..., None]
    elif kind == "wood":
        grain = np.sin(xx * 0.035 + 2.0 * np.sin(yy * 0.006)) * 3.2
        base[..., :3] += grain[..., None]
    elif kind == "normal":
        ridge = np.sin(xx * 0.035 + 1.8 * np.sin(yy * 0.006))
        base[..., 0] += ridge * 2.0
        base[..., 1] += ridge * 1.2
    # Preserve alpha from the enlarged source. Avoid creating opaque pixels.
    base[..., 3:4] = np.asarray(
        rgba.resize((out_w, out_h), Image.Resampling.NEAREST), dtype=np.float32
    )[..., 3:4]
    return Image.fromarray(np.uint8(np.clip(np.rint(base), 0, 255)), "RGBA")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--kind", choices=KINDS, default="plain")
    ap.add_argument("--scale", type=int, choices=(1, 2, 3, 4), default=2)
    args = ap.parse_args()
    if not args.source.is_file():
        raise SystemExit(f"source not found: {args.source}")
    if args.output.exists():
        raise SystemExit("Output exists. Choose a new filename.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    enhance(Image.open(args.source), args.kind, args.scale).save(
        args.output, format="PNG"
    )
    print(f"wrote {args.output} ({args.output.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
