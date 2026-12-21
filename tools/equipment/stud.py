"""Generate Ice 74 style rivet geometry on one selected triangular OBJ face."""

import argparse
from pathlib import Path
import numpy as np

RINGS = [
    (1, -0.32),
    (0.96, 0.10),
    (0.82, 0.28),
    (0.62, 0.32),
    (0.49, 0.23),
    (0.37, 0.38),
    (0.22, 0.47),
]


def rivet(vertices, radius):
    p = np.asarray(vertices, dtype=float)
    if (
        p.shape != (3, 3)
        or not np.isfinite(p).all()
        or not np.isfinite(radius)
        or radius <= 0
    ):
        raise ValueError("Expected a finite triangular face and positive radius")
    a, b = p[1:] - p[0]
    axis = np.cross(a, b)
    area2 = np.linalg.norm(axis)
    if area2 < 1e-10:
        raise ValueError("Degenerate face")
    if radius >= area2 / (3 * max(map(np.linalg.norm, (a, b, b - a)))):
        raise ValueError("Reduce radius to fit the face")
    normal = axis / area2
    u = a / np.linalg.norm(a)
    v = np.cross(normal, u)
    theta = np.arange(12)[:, None] * np.pi / 6
    radial = u * np.cos(theta) + v * np.sin(theta)
    center = p.mean(axis=0)
    rings = [center + radius * (r * radial + h * normal) for r, h in RINGS]
    points = np.vstack([*rings, center + radius * 0.49 * normal])
    faces = []
    for j in range(12):
        x, y = j, (j + 1) % 12
        for _ in range(len(RINGS) - 1):
            faces.extend([(x, y, y + 12), (x, y + 12, x + 12)])
            x += 12
            y += 12
        faces.append((x, y, len(points) - 1))
    return points, faces


def append_stud(text, face_index, radius):
    verts, faces = [], []
    for line in text.splitlines():
        fields = line.split("#")[0].split()
        if fields[:1] == ["v"]:
            verts.append(list(map(float, fields[1:4])))
        elif fields[:1] == ["f"]:
            indices = [int(t.split("/")[0]) for t in fields[1:]]
            if any(i <= 0 or i > len(verts) for i in indices):
                raise ValueError("Use absolute one-based OBJ indices")
            faces.append(indices)
    if not 1 <= face_index <= len(faces):
        raise ValueError("Face numbers start at 1")
    pts, tris = rivet([verts[i - 1] for i in faces[face_index - 1]], radius)
    lines = [text.rstrip(), "g gilt_stud"]
    lines.extend("v %.10g %.10g %.10g" % tuple(p) for p in pts)
    lines.extend(
        "f " + " ".join(str(len(verts) + 1 + i) for i in face) for face in tris
    )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--face", type=int, required=True)
    p.add_argument("--radius", type=float, required=True)
    a = p.parse_args()
    result = append_stud(a.input.read_text(encoding="utf-8"), a.face, a.radius)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open("x", encoding="utf-8") as f:
        f.write(result)
