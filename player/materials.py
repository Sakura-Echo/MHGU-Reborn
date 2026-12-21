"""Bake one representative sRGB albedo per V4 ray-tracing triangle.

The triangle order deliberately mirrors ForestLightV3/source/rt_scene.py:
all retained opaque triangles first, followed by alpha-cutout triangles.  The
payload is small enough to keep in a storage buffer and lets the V4 path
tracer use material colour at a secondary hit without sampling game textures.
Only authored Ancient Forest stage textures are read.  No game files are
modified.
"""
from pathlib import Path
import json, struct, sys
import numpy as np

from geometry import mats, geo, faces
import arcpack, mod, tex

MAGIC, VERSION = 0x31424C41, 1       # bytes spell ALB1
STAGE = ORIGINAL = OUT = None
ALPHA_NAMES = ("leaf00", "leaf01", "leaf02", "leaf03", "leaf04", "tuta00")
SKIP_NAMES = ("sky", "enkei", "ita", "kage", "arizuka", "dead", "mizu", "moyou")


def get_uv(raw, stride):
    off = 16 if stride == 24 else (20 if stride == 28 else 24)
    return raw[:, :, off:off + 4].copy().view("<f2").reshape(len(raw), 3, 2).astype(np.float32)


def load_stage():
    if not STAGE.is_file() or not ORIGINAL.is_file():
        raise FileNotFoundError("Ancient Forest m01d/a02 stage archive")
    stage_entries = arcpack.read(STAGE.read_bytes())[1]
    original_entries = arcpack.read(ORIGINAL.read_bytes())[1]
    stage = mod.parse(next(d for n, k, d in stage_entries if k == 0x58A15856 and "-" not in n))
    original = mod.parse(next(d for n, k, d in original_entries if k == 0x58A15856 and "-" not in n))
    mrl = next(d for n, k, d in original_entries if k == 0x2749C8A8 and "-" not in n)
    names = [str(x).removesuffix("_BM").lower() for x in mats(original, mrl)]
    textures = {}
    texture_sizes = {}
    for n, k, d in original_entries:
        low = n.lower()
        if k != 0x241F5DEB or not low.endswith("_bm"):
            continue
        key = low.rsplit("-", 1)[-1].removesuffix("_bm")
        try:
            image = np.asarray(tex.decode_gu(tex.parse(d)), dtype=np.uint8)
            if image.ndim != 3 or image.shape[2] < 3:
                continue
            textures[key] = np.ascontiguousarray(image[:, :, :3])
            texture_sizes[key] = [int(image.shape[1]), int(image.shape[0])]
        except Exception as exc:
            print("texture decode skipped", key, type(exc).__name__, file=sys.stderr)
    return stage, names, textures, texture_sizes


def bilinear(image, uv):
    """Sample RGB with repeat addressing and bilinear filtering."""
    h, w = image.shape[:2]
    p = np.mod(uv, 1.0) * np.array([w, h], dtype=np.float32) - .5
    x0 = np.floor(p[:, 0]).astype(np.int64)
    y0 = np.floor(p[:, 1]).astype(np.int64)
    fx = p[:, 0] - x0
    fy = p[:, 1] - y0
    x0 %= w; y0 %= h
    x1 = (x0 + 1) % w; y1 = (y0 + 1) % h
    a = image[y0, x0].astype(np.float32)
    b = image[y0, x1].astype(np.float32)
    c = image[y1, x0].astype(np.float32)
    d = image[y1, x1].astype(np.float32)
    return (a * ((1-fx)*(1-fy))[:, None] + b * (fx*(1-fy))[:, None] +
            c * ((1-fx)*fy)[:, None] + d * (fx*fy)[:, None])


def representative(image, uv):
    # Four coherent points reduce single-texel noise on tiny foliage triangles.
    center = uv.mean(axis=1)
    pts = np.concatenate((center[:, None, :], uv), axis=1)
    out = np.stack([bilinear(image, pts[:, i]) for i in range(4)], axis=1)
    return out.mean(axis=1)


def build():
    stage, names, textures, texture_sizes = load_stage()
    opaque_uv, cutout_uv, kinds = [], [], []
    material_counts = {}
    fallback = {}
    for i, mesh in enumerate(stage["mesh_list"]):
        name = names[mesh["material"]] if mesh["material"] < len(names) else "?"
        p, vertex, index = geo(stage, i)
        tri_index = faces(index, mesh["minV"])
        if len(tri_index) == 0:
            continue
        q = p[tri_index].astype(np.float32) / 100.0
        near = ((np.max(np.abs(q[:, :, [0, 2]]), axis=(1, 2)) < 80.0) &
                (q[:, :, 1].min(axis=1) > -12.0) & (q[:, :, 1].max(axis=1) < 70.0))
        if not np.any(near):
            continue
        uv = get_uv(vertex[tri_index[near]], mesh["stride"])
        qn = int(len(uv)); material_counts[name] = material_counts.get(name, 0) + qn
        if name.startswith(ALPHA_NAMES):
            cutout_uv.append((name, uv)); kinds.append("alpha")
        elif name.startswith(SKIP_NAMES):
            continue
        else:
            opaque_uv.append((name, uv)); kinds.append("opaque")
    # The two lists are kept separately so their concatenation is identical to rt_scene.bin.
    rows = opaque_uv + cutout_uv
    rgba = []
    for name, uv in rows:
        image = textures.get(name)
        if image is None:
            # A missing BM is explicit and auditable. It is preferable to a black secondary hit.
            fallback[name] = fallback.get(name, 0) + len(uv)
            rgb = np.full((len(uv), 3), 128.0, dtype=np.float32)
        else:
            rgb = representative(image, uv)
        rgba.append(np.concatenate((np.clip(np.rint(rgb), 0, 255).astype(np.uint8),
                                   np.full((len(rgb), 1), 255, dtype=np.uint8)), axis=1))
    pixels = np.concatenate(rgba, axis=0) if rgba else np.empty((0, 4), dtype=np.uint8)
    opaque_count = sum(len(x[1]) for x in opaque_uv)
    alpha_count = sum(len(x[1]) for x in cutout_uv)
    assert len(pixels) == opaque_count + alpha_count
    header = struct.pack("<8I", MAGIC, VERSION, opaque_count, alpha_count, 4, 1, 4, 0)
    payload = header + pixels.tobytes()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "albedo.bin").write_bytes(payload)
    meta = {
        "magic": hex(MAGIC), "version": VERSION,
        "format": "little-endian uint32 header + RGBA8 sRGB, opaque then alpha",
        "opaque_triangles": opaque_count, "alpha_triangles": alpha_count,
        "triangles": len(pixels), "bytes": len(payload), "sample_points": 4,
        "texture_count": len(textures), "texture_sizes": texture_sizes,
        "material_triangles": material_counts, "fallback_material_triangles": fallback,
        "source_stage": str(STAGE), "source_textures": str(ORIGINAL),
        "layout": ["header 8x u32", "per triangle RGBA8 sRGB representative"],
    }
    (OUT / "albedo.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf8")
    return meta


def verify():
    raw = (OUT / "albedo.bin").read_bytes()
    h = struct.unpack_from("<8I", raw)
    assert h[0] == MAGIC and h[1] == VERSION and h[4] == 4 and h[5] == 1
    count = h[2] + h[3]
    assert len(raw) == 32 + count * 4
    px = np.frombuffer(raw, dtype=np.uint8, offset=32).reshape(count, 4)
    assert len(px) == count and np.all(px[:, 3] == 255)
    return {"bytes": len(raw), "header": list(h), "rgb_min": px[:, :3].min(axis=0).tolist(),
            "rgb_max": px[:, :3].max(axis=0).tolist(), "alpha_opaque": int(np.count_nonzero(px[:, 3] == 255))}
