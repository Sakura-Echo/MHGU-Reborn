"""Apply a conservative Forest Light relief field to an OBJ terrain mesh.

OBJ is used here as an open interchange format for testing and for adapters.
This does not encode game meshes. Face tokens, UVs and normals are retained.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import Iterable


def relief_at(x: float, z: float, zone: int) -> float:
    """The Ice 23 clustered relief field at one model-space position."""
    phase = 0.83 * int(zone) + 1.37
    broad = math.sin(0.00175 * x + 0.00113 * z + phase)
    broad += 0.52 * math.sin(0.00335 * x - 0.00245 * z + 1.7 * phase)
    ridge = math.sin(0.0107 * x + 0.0071 * z + 0.8 * math.sin(0.0021 * z + phase))
    gate = 0.5 + 0.5 * math.sin(0.00083 * x - 0.00117 * z + 1.9 * phase)
    gate = gate * gate * (3.0 - 2.0 * gate)
    band = max(0.0, ridge - 0.08) / 0.92
    grain = math.sin(0.028 * x - 0.021 * z + phase) * math.cos(0.019 * z + 0.014 * x)
    return 0.34 * broad + (0.46 * band + 0.20 * grain) * gate - 0.10


def _parse_vertex(line: str) -> tuple[float, float, float] | None:
    fields = line.split()
    if len(fields) < 4 or fields[0] != "v":
        return None
    try:
        return float(fields[1]), float(fields[2]), float(fields[3])
    except ValueError as exc:
        raise ValueError(f"invalid OBJ vertex: {line.rstrip()}") from exc


def _face_indices(line: str, vertex_count: int) -> list[int]:
    fields = line.split()
    if not fields or fields[0] != "f":
        return []
    if len(fields) < 4:
        raise ValueError("Face must contain at least three indices")
    result = []
    for token in fields[1:]:
        try:
            index = int(token.split("/", 1)[0])
        except ValueError as exc:
            raise ValueError(f"invalid OBJ face token: {token}") from exc
        if index == 0 or abs(index) > vertex_count:
            raise ValueError(f"OBJ face index out of range: {index}")
        result.append(index if index > 0 else vertex_count + index + 1)
    return result


def check_triangles(text: str) -> int:
    """Validate face indices and return the equivalent triangle count."""
    vertices = 0
    triangles = 0
    for line in text.splitlines():
        vertices += int(_parse_vertex(line) is not None)
        ids = _face_indices(line.partition("#")[0], vertices)
        if ids:
            triangles += len(ids) - 2
    return triangles


def augment_obj(
    text: str,
    zone: int,
    amplitude: float = 0.12,
    pin_margin: float = 0.01,
    groups: Iterable[str] | None = None,
) -> tuple[str, dict[str, int | float]]:
    """Return modified OBJ text and stats, keeping UV and face topology intact.

    ``pin_margin`` is a fraction of the X/Z extent. Vertices on the authored
    boundary stay fixed, protecting seams and the collision envelope. ``groups``
    optionally limits changes to named OBJ groups. The default processes every
    vertex because a dedicated terrain OBJ is expected.
    """
    if (
        not math.isfinite(amplitude)
        or not math.isfinite(pin_margin)
        or amplitude < 0
        or pin_margin < 0
        or pin_margin >= 0.5
    ):
        raise ValueError("amplitude must be non-negative and pin_margin in [0,.5)")
    lines = text.splitlines(keepends=True)
    points = [_parse_vertex(line) for line in lines]
    verts = [p for p in points if p is not None]
    if not verts:
        raise ValueError("OBJ contains no vertices")
    # Validate topology before touching output.
    check_triangles(text)
    xs = [p[0] for p in verts]
    zs = [p[2] for p in verts]
    xmin, xmax, zmin, zmax = min(xs), max(xs), min(zs), max(zs)
    mx = max((xmax - xmin) * pin_margin, 1e-9)
    mz = max((zmax - zmin) * pin_margin, 1e-9)
    allowed = {g for g in groups or ()}
    selected, excluded = set(), set()
    index = 0
    active = set()
    for line, point in zip(lines, points):
        index += int(point is not None)
        tokens = line.partition("#")[0].split()
        if tokens[:1] == ["g"]:
            active = set(tokens[1:])
        ids = _face_indices(line.partition("#")[0], index)
        (selected if active & allowed else excluded).update(ids)
    movable = selected - excluded
    if allowed and not selected:
        raise ValueError("No faces matched the requested groups")
    index = 0
    changed = pinned = 0
    out = []
    for line, point in zip(lines, points):
        if point is None:
            out.append(line)
            continue
        index += 1
        x, y, z = point
        if not all(map(math.isfinite, point)):
            raise ValueError("Invalid coordinate")
        at_boundary = (
            x - xmin <= mx or xmax - x <= mx or z - zmin <= mz or zmax - z <= mz
        )
        in_group = not allowed or index in movable
        if at_boundary or not in_group:
            pinned += int(at_boundary)
            out.append(line)
            continue
        delta = amplitude * relief_at(x * 100.0, z * 100.0, zone)
        ending = "\n" if line.endswith("\n") else ""
        tokens = line.split()
        tokens[2] = str(y + delta)
        out.append(" ".join(tokens) + ending)
        changed += 1
    return "".join(out), {
        "vertices": len(verts),
        "changed": changed,
        "pinned": pinned,
        "triangles": check_triangles(text),
        "amplitude": amplitude,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--zone", type=int, required=True)
    parser.add_argument("--amplitude", type=float, default=0.12)
    parser.add_argument("--pin-margin", type=float, default=0.01)
    parser.add_argument("--group", action="append", dest="groups")
    args = parser.parse_args()
    text = args.input.read_text(encoding="utf-8")
    result, stats = augment_obj(
        text, args.zone, args.amplitude, args.pin_margin, args.groups
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="") as out:
        out.write(result)
    print(stats)


if __name__ == "__main__":
    main()
