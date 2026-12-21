"""Synthetic regression tests shared across the authoring tools."""

from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from demo import fixture

ROOT = Path(__file__).resolve().parent
for folder in ("tools", "tools/monsters", "tools/equipment", "tools/maps"):
    sys.path.insert(0, str(ROOT / folder))
import partial_arc as arc
from stage_mod import stage
from prepare import prepare, remap
from atlas import atlas
from stud import rivet
from terrain_obj import augment_obj


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_partial_round_trip(self):
        arc.demo(self.root)
        base = arc.read(self.root / "base.arc")
        patch = arc.read(self.root / "patch.arc")
        self.assertEqual(base | patch, arc.read(self.root / "edited.arc"))
        self.assertEqual(arc.verify(base, patch), 1)
        with self.assertRaises(FileExistsError):
            arc.write(self.root / "base.arc", patch)
        with self.assertRaises(ValueError):
            arc.verify(base, {("missing", 1): b"bad"})
        with self.assertRaises(ValueError):
            arc.diff(base, patch)

    def test_staging(self):
        arc.demo(self.root)
        native = self.root / "nativeNX"
        original = native / "arc/enemy/test.arc"
        original.parent.mkdir(parents=True)
        (self.root / "base.arc").rename(original)
        patch = self.root / "patch.arc"
        dest = stage(native, original, patch, self.root / "candidate")
        self.assertEqual(dest.read_bytes(), patch.read_bytes())
        self.assertEqual(dest.name, original.name)
        with self.assertRaises(FileExistsError):
            stage(native, original, patch, self.root / "candidate")
        with self.assertRaises(ValueError):
            stage(native, original, patch, native)

    def test_truncated_arc(self):
        arc.demo(self.root)
        p = self.root / "patch.arc"
        p.write_bytes(p.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            arc.read(p)

    def test_skin_and_tangent(self):
        source = self.root / "sample.dae"
        source.write_text(fixture(), encoding="utf-8")
        prepare(source, self.root / "out", {"root": 1, "tip": 4}, "body")
        with np.load(self.root / "out/part-000.npz", allow_pickle=False) as part:
            np.testing.assert_allclose(part["weights"].sum(1), 1)
            self.assertEqual(list(part["bones"][1, :2]), [4, 1])
            np.testing.assert_allclose((part["normals"] * part["tangents"]).sum(1), 0)
            self.assertLess(part["uv"].max(), 0.85)

    def test_merge_and_missing_bone(self):
        args = (["a", "b"], np.array([[0, 1]]), np.array([[0.8, 0.2]]))
        bones, weights = remap(*args, {"a": 2, "b": 2})
        self.assertEqual(list(weights[0]), [1, 0])
        self.assertEqual(bones[0, 0], 2)
        with self.assertRaises(ValueError):
            remap(*args, {"a": 2})

    def test_padding(self):
        inputs = {
            key: Image.new("RGBA", (8, 8), (v, 9, 8, 0))
            for key, v in zip(("body", "original", "eye"), (30, 60, 90))
        }
        image = atlas(inputs, 512, 512)
        self.assertEqual(
            [image.getpixel(p)[0] for p in [(0, 0), (437, 0), (438, 80)]], [30, 60, 90]
        )

    def test_rivet(self):
        triangle = [[0, 0, 0], [3, 0, 0], [0, 3, 0]]
        pts, faces = rivet(triangle, 0.1)
        self.assertEqual((len(pts), len(faces)), (85, 156))
        self.assertLess(np.max(faces), len(pts))
        with self.assertRaises(ValueError):
            rivet(triangle, 2)

    def test_shared_boundary(self):
        mesh = "v 0 0 0\nv 1 0 1\nv 2 0 0\nv 0 0 2\nv .5 0 .5\ng land\nf 1 2 5\ng river\nf 3 4 2\n"
        result, stats = augment_obj(mesh, 6, groups=["land"])
        self.assertEqual(stats["changed"], 1)
        self.assertEqual(result.splitlines()[1], "v 1 0 1")


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Workflow)
    for folder in ("tools", "tools/monsters", "tools/equipment", "tools/maps"):
        suite.addTests(unittest.TestLoader().discover(str(ROOT / folder)))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
