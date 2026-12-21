"""Convert an Ice 24 style skinned DAE to one numeric NPZ per material primitive."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from collada import parse_doc
from shading import shading


def remap(names, bones, weights, mapping):
    # Merge duplicate destinations before normalization (e.g. two toe links).
    result = np.zeros_like(bones)
    amount = np.zeros_like(weights)
    for i, (joints, values) in enumerate(zip(bones, weights, strict=True)):
        merged = {}
        for j, weight in zip(joints, values, strict=True):
            if weight <= 0:
                continue
            dest = mapping.get(names[j])
            if type(dest) is not int or not 0 <= dest <= 255:
                raise ValueError(f"Missing or invalid target joint: {names[j]}")
            merged[dest] = merged.get(dest, 0.0) + float(weight)
        for k, (idx, value) in enumerate(sorted(merged.items(), key=lambda x: -x[1])):
            result[i, k], amount[i, k] = idx, value
    if not np.allclose(amount.sum(axis=1), 1, atol=1e-5):
        raise ValueError("Broken weights")
    return result, amount / amount.sum(axis=1, keepdims=True)


def prepare(source, output, mapping=None, chart=None):
    parts, _ = parse_doc(source.read_bytes())
    if not parts:
        raise ValueError("No skinned triangles")
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for index, part in enumerate(parts):
        xyz, uv, faces = (part[key] for key in ("xyz", "uv", "faces"))
        bones, weights = part["bones"], part["weights"]
        if not all(
            np.isfinite(v).all() for v in (xyz, uv, weights, part["inverse_bind"])
        ):
            raise ValueError("Non-finite geometry or skin data")
        if mapping is not None:
            bones, weights = remap(part["joint_names"], bones, weights, mapping)
        if chart:
            if uv.min() < 0 or uv.max() > 1:
                raise ValueError(
                    "Tiled UVs need manual unwrapping before atlas mapping"
                )
            x, y, size = CHARTS[chart]
            uv = (uv * size + np.array([x, y], dtype=np.float32)) / 4096
        tri = xyz[faces]
        areas = np.linalg.norm(
            np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1
        )
        if np.any(areas <= 1e-12):
            raise ValueError(f"Degenerate faces in part {index}")
        normals, tangents, sign = shading(xyz, uv, faces)
        file = f"part-{index:03}.npz"
        np.savez_compressed(
            output / file,
            xyz=xyz,
            uv=uv,
            faces=faces,
            bones=bones,
            weights=weights,
            normals=normals,
            tangents=tangents,
            tangent_sign=sign,
            source_inverse_bind=part["inverse_bind"],
        )
        rows.append(
            dict(
                file=file,
                material=part["material"],
                source_joints=part["joint_names"],
                vertices=len(xyz),
                triangles=len(faces),
                chart=chart,
                target_map=mapping,
            )
        )
    (output / "parts.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    return rows


CHARTS = {"body": (16, 16, 3456), "original": (3504, 16, 576), "eye": (3504, 640, 256)}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument(
        "--map", type=Path, help="JSON mapping source joint names to target indices"
    )
    p.add_argument("--chart", choices=CHARTS)
    a = p.parse_args()
    mapping = json.loads(a.map.read_text(encoding="utf-8-sig")) if a.map else None
    print("Prepared parts:", len(prepare(a.source, a.output, mapping, a.chart)))
