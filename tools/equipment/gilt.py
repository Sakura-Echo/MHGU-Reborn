"""Generate a restrained gold/steel detail pass for an owned RGBA plate.

This is the public, game-independent part of the Ice 74 gilt armour method.
It operates on one PNG and leaves ARC binding and game files to the owner.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

SLOTS = ("helm", "arm", "body", "wst", "leg")


def _blur(a: np.ndarray, radius: float) -> np.ndarray:
    # Pillow's GaussianBlur is reliable for 8-bit L on all supported versions.
    # Normalize signed noise for the round trip, then restore its range.
    scale = float(max(1e-6, np.max(np.abs(a))))
    encoded = np.uint8(np.clip((a / scale + 1) * 127.5, 0, 255))
    blurred = np.asarray(
        Image.fromarray(encoded, mode="L").filter(ImageFilter.GaussianBlur(radius)),
        dtype=np.float32,
    )
    return (blurred / 127.5 - 1) * scale


def detail(image: Image.Image, slot: str, size: int = 1024) -> Image.Image:
    """Add UV-space grain, engraved variation and restrained bevel lighting."""
    if slot not in SLOTS:
        raise ValueError(f"slot must be one of {SLOTS}")
    src = image.convert("RGBA")
    rgba = np.asarray(
        src.resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32
    )
    rgb, alpha = rgba[..., :3], rgba[..., 3]
    lum = rgb.mean(axis=2)
    y, x = np.indices((size, size), dtype=np.float32)
    gold = np.clip((rgb[..., 0] - rgb[..., 2] - 11) / 42, 0, 1)
    steel = np.clip((lum - 61) / 46, 0, 1) * (1 - gold)
    seed = sum(map(ord, slot))
    rng = np.random.default_rng(seed)
    noise = rng.normal(size=(size, size)).astype(np.float32)
    grain = _blur(noise, 0.45) * 12 + _blur(noise, 1.3) * 16
    base = _blur(lum, 2.1)
    gy, gx = np.gradient(base)
    # Broad lines echo the original plate engraving while preserving its palette.
    weave = 4 * np.sin(x * 1.38 + y * 0.37) * np.sin(y * 1.47 - x * 0.23)
    dh = gold * (grain + 3 * np.sin(x * 0.09 + y * 0.02)) + steel * grain * 0.55
    dh += (1 - gold) * (1 - steel) * np.clip(lum / 38, 0, 1) * weave
    dh += np.clip(-0.42 * gy - 0.26 * gx, -10, 10)
    # Subtle local bevel; never replaces the source geometry or colour.
    dh += 0.41 * (lum - base)
    out = np.empty_like(rgba)
    out[..., :3] = np.clip(rgb + dh[..., None], 0, 255)
    out[..., 3] = alpha
    return Image.fromarray(np.uint8(np.rint(out)), "RGBA")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--slot", choices=SLOTS, default="body")
    ap.add_argument("--size", type=int, default=1024)
    args = ap.parse_args()
    if not args.source.is_file():
        raise SystemExit(f"source not found: {args.source}")
    if not 32 <= args.size <= 4096:
        raise SystemExit("--size must be between 32 and 4096")
    if args.output.exists():
        raise SystemExit("Output exists. Choose a new filename.")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    detail(Image.open(args.source), args.slot, args.size).save(args.output, "PNG")
    print(f"wrote {args.output} ({args.output.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
