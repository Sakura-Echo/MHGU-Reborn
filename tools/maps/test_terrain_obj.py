import unittest
from terrain_obj import augment_obj, check_triangles


FIXTURE = """# terrain fixture\nv -1 0 -1\nv 1 0 -1\nv 1 0 1\nv -1 0 1\nvt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\ng ground\nf 1/1 2/2 3/3 4/4\n"""


class TerrainObjTests(unittest.TestCase):
    def test_preserves_topology_uv_and_pins_boundary(self):
        out, stats = augment_obj(FIXTURE, zone=6, amplitude=0.12, pin_margin=0.01)
        self.assertEqual(check_triangles(FIXTURE), 2)
        self.assertEqual(check_triangles(out), 2)
        self.assertEqual(stats["changed"], 0)
        self.assertIn("vt 1 1", out)
        self.assertIn("f 1/1 2/2 3/3 4/4", out)

    def test_interior_vertex_changes(self):
        text = FIXTURE.replace("v 1 0 1", "v 0.1 0 0.1")
        out, stats = augment_obj(text, zone=2, amplitude=0.12, pin_margin=0.01)
        self.assertEqual(stats["changed"], 1)
        self.assertNotEqual(out.splitlines()[3], text.splitlines()[3])

    def test_rejects_bad_face(self):
        with self.assertRaises(ValueError):
            augment_obj(FIXTURE.replace("f 1/1", "f 9/1"), zone=2)


if __name__ == "__main__":
    unittest.main()
