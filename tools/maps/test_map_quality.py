import unittest
from map_quality import terrain_relief, water_ripple, bounded_displacement


class MapQualityTests(unittest.TestCase):
    def test_deterministic_and_bounded(self):
        a = terrain_relief(8, 6, 2, 0.4)
        self.assertEqual(a, terrain_relief(8, 6, 2, 0.4))
        clipped = bounded_displacement(a, 0.1)
        self.assertLessEqual(max(map(max, clipped)), 0.1)
        self.assertGreaterEqual(min(map(min, clipped)), -0.1)

    def test_water_shape_and_phase(self):
        a = water_ripple(4, 3, 0.0)
        b = water_ripple(4, 3, 0.4)
        self.assertEqual((len(a), len(a[0])), (3, 4))
        self.assertNotEqual(a, b)


if __name__ == "__main__":
    unittest.main()
