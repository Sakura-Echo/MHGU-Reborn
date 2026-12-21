import tempfile
import unittest
from PIL import Image
from detail_texture import enhance


class DetailTextureTests(unittest.TestCase):
    def test_scale_and_alpha_are_preserved(self):
        with tempfile.TemporaryDirectory():
            src = Image.new("RGBA", (9, 7), (70, 90, 110, 0))
            src.putpixel((4, 3), (200, 120, 20, 255))
            out = enhance(src, "metal", 2)
            self.assertEqual(out.size, (18, 14))
            self.assertEqual(out.getpixel((0, 0))[3], 0)
            self.assertGreater(out.getpixel((8, 6))[3], 200)

    def test_invalid_material_fails(self):
        with self.assertRaises(ValueError):
            enhance(Image.new("RGBA", (2, 2)), "monster", 2)


if __name__ == "__main__":
    unittest.main()
