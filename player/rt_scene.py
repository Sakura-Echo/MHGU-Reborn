"""Build the V3 static ray-query scene from the authored Ancient Forest stage.

The file is deliberately independent of ForestLight V2.  It contains a flat
triangle stream for the opaque scene, then a triangle stream for leaf and vine
cutouts, followed by the original alpha textures as small R8 layers.  The V3
host can upload this stream into BLASes without guessing from a shadow atlas.
"""
from pathlib import Path
import json, struct, sys
import numpy as np

from geometry import mats, geo, faces
import arcpack, mod, tex

MAGIC, VERSION = 0x33474C46, 1
ATLAS = 1024
STAGE = ORIGINAL = OUT = None
ALPHA_NAMES = ("leaf00", "leaf01", "leaf02", "leaf03", "leaf04", "tuta00")
SKIP_NAMES = ("sky", "enkei", "ita", "kage", "arizuka", "dead", "mizu", "moyou")

def load_stage():
    if not STAGE.is_file() or not ORIGINAL.is_file():
        raise FileNotFoundError("Ancient Forest m01d/a02 stage archive")
    entries = arcpack.read(STAGE.read_bytes())[1]
    original_entries = arcpack.read(ORIGINAL.read_bytes())[1]
    stage = mod.parse(next(d for n,k,d in entries if k == 0x58a15856 and '-' not in n))
    original = mod.parse(next(d for n,k,d in original_entries if k == 0x58a15856 and '-' not in n))
    mrl = next(d for n,k,d in original_entries if k == 0x2749c8a8 and '-' not in n)
    names = [str(x).removesuffix('_BM').lower() for x in mats(original, mrl)]
    alpha = {}
    for n,k,d in original_entries:
        low = n.lower()
        if k != 0x241f5deb or not low.endswith('_bm'):
            continue
        key = low.rsplit('-', 1)[-1].removesuffix('_bm')
        if key not in ALPHA_NAMES:
            continue
        try:
            image = tex.decode_gu(tex.parse(d))
            alpha[key] = np.asarray(image[:, :, 3], dtype=np.uint8)
        except Exception as exc:
            print('alpha decode skipped', key, type(exc).__name__, file=sys.stderr)
    return stage, names, alpha

def get_uv(raw, stride):
    # This is the same vertex layout used by the verified V2 canopy alpha bake.
    off = 16 if stride == 24 else (20 if stride == 28 else 24)
    uv = raw[:, :, off:off+4].copy().view('<f2').reshape(len(raw), 3, 2)
    return uv.astype(np.float32)

def resample_alpha(image):
    h,w = image.shape
    yy = np.minimum((np.arange(ATLAS) * h // ATLAS), h - 1)
    xx = np.minimum((np.arange(ATLAS) * w // ATLAS), w - 1)
    return np.ascontiguousarray(image[yy[:, None], xx[None, :]], dtype=np.uint8)

def build():
    stage, names, alpha_images = load_stage()
    opaque = []
    cutout = []
    cutout_uv = []
    cutout_layers = []
    material_counts = {}
    excluded = {}
    for i, mesh in enumerate(stage['mesh_list']):
        name = names[mesh['material']] if mesh['material'] < len(names) else '?'
        p, vertex, index = geo(stage, i)
        tri_index = faces(index, mesh['minV'])
        if len(tri_index) == 0:
            continue
        q = p[tri_index].astype(np.float32) / 100.0
        # The stage archive also carries distant backdrop cards and far
        # routing geometry.  Keep the playable Ancient Forest volume around
        # the 2-zone spawn, matching V2's validated [-80,80] culling envelope.
        near = (np.max(np.abs(q[:, :, [0, 2]]), axis=(1, 2)) < 80.0) & (q[:, :, 1].min(axis=1) > -12.0) & (q[:, :, 1].max(axis=1) < 70.0)
        q = q[near]
        tri_index = tri_index[near]
        material_counts[name] = material_counts.get(name, 0) + len(q)
        if name.startswith(ALPHA_NAMES):
            image = alpha_images.get(name)
            if image is None:
                excluded[name] = excluded.get(name, 0) + len(q)
                continue
            uv = get_uv(vertex[tri_index], mesh['stride'])
            for tri, texuv in zip(q, uv):
                cutout.append(tri.reshape(-1))
                cutout_uv.append(texuv.reshape(-1))
                cutout_layers.append(ALPHA_NAMES.index(name))
            continue
        if name.startswith(SKIP_NAMES):
            excluded[name] = excluded.get(name, 0) + len(q)
            continue
        # Retain actual stage geometry.  The RT host may cull the far clip; no
        # world-space clipping or proxy boxes are introduced here.
        opaque.extend(q.reshape(-1, 9))
    opaque_a = np.asarray(opaque, dtype='<f4').reshape(-1, 9)
    cutout_a = np.asarray(cutout, dtype='<f4').reshape(-1, 9)
    uv_a = np.asarray(cutout_uv, dtype='<f4').reshape(-1, 6)
    layer_a = np.asarray(cutout_layers, dtype='<f4').reshape(-1, 1)
    if len(cutout_a):
        cutout_meta = np.concatenate((uv_a, layer_a, np.zeros((len(layer_a), 1), dtype='<f4')), axis=1)
    else:
        cutout_meta = np.empty((0, 8), dtype='<f4')
    layers = [resample_alpha(alpha_images[n]) for n in ALPHA_NAMES]
    header = struct.pack('<8I', MAGIC, VERSION, len(opaque_a), len(cutout_a), ATLAS, ATLAS, len(layers), 0)
    payload = b''.join((header, opaque_a.tobytes(), cutout_a.tobytes(), cutout_meta.tobytes(), *(a.tobytes() for a in layers)))
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / 'rt_scene.bin'
    dest.write_bytes(payload)
    meta = {
        'magic': hex(MAGIC), 'version': VERSION, 'format': 'little-endian uint32/float32/R8',
        'source_stage': str(STAGE), 'world_units': 'metres (source centimetres / 100)',
        'opaque_triangles': int(len(opaque_a)), 'alpha_triangles': int(len(cutout_a)),
        'atlas': [ATLAS, ATLAS], 'alpha_layers': ALPHA_NAMES, 'alpha_source_sizes': {n:list(alpha_images[n].shape[::-1]) for n in ALPHA_NAMES},
        'bytes': len(payload), 'material_triangles': material_counts, 'excluded_triangles': excluded,
        'layout': ['header 8x u32', 'opaque xyz triangles', 'alpha xyz triangles', 'alpha uv0uv1uv2 layer reserved', 'R8 alpha layers row-major'],
    }
    (OUT / 'rt_scene.json').write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding='utf8')
    return meta

def verify():
    p = OUT / 'rt_scene.bin'
    raw = p.read_bytes()
    h = struct.unpack_from('<8I', raw)
    assert h[0] == MAGIC and h[1] == VERSION and h[4] == h[5] == ATLAS
    off = 32 + h[2] * 9 * 4 + h[3] * 9 * 4 + h[3] * 8 * 4
    assert len(raw) == off + h[6] * ATLAS * ATLAS
    xyz = np.frombuffer(raw, dtype='<f4', count=(h[2] + h[3]) * 9, offset=32)
    assert np.isfinite(xyz).all() and np.abs(xyz).max() < 200
    uv = np.frombuffer(raw, dtype='<f4', count=h[3] * 8, offset=32 + (h[2] + h[3]) * 9 * 4).reshape(-1, 8)
    assert np.isfinite(uv).all() and np.all(uv[:, :6] > -8) and np.all(uv[:, :6] < 8)
    return {'bytes': len(raw), 'header': list(h), 'xyz_min': xyz.min(axis=0).tolist(), 'xyz_max': xyz.max(axis=0).tolist(), 'uv_min': uv[:, :6].min(axis=0).tolist() if len(uv) else [], 'uv_max': uv[:, :6].max(axis=0).tolist() if len(uv) else []}
