import unittest
from PIL import Image
from gilt import SLOTS, detail


class GiltTests(unittest.TestCase):
    def test_all_slots_keep_rgba_and_dimensions(self):
        source = Image.new("RGBA", (23, 17), (95, 70, 42, 255))
        source.putpixel((0, 0), (1, 2, 3, 0))
        for slot in SLOTS:
            candidate = detail(source, slot, 64)
            self.assertEqual(candidate.size, (64, 64))
            self.assertEqual(candidate.getpixel((0, 0))[3], 0)

    def test_slot_seed_is_deterministic_and_distinct(self):
        source = Image.new("RGBA", (16, 16), (160, 130, 70, 255))
        a = detail(source, "helm", 64).tobytes()
        b = detail(source, "helm", 64).tobytes()
        c = detail(source, "body", 64).tobytes()
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_unknown_slot_fails(self):
        with self.assertRaises(ValueError):
            detail(Image.new("RGBA", (4, 4)), "tail", 64)
