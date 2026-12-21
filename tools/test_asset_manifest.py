import json
import tempfile
import unittest
from pathlib import Path

from asset_manifest import digest, manifest


class ManifestTests(unittest.TestCase):
    def test_digest_and_relative_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "nested").mkdir()
            (root / "nested" / "a.bin").write_bytes(b"MHGU\0")
            rows = manifest([root])
            self.assertEqual(rows[0]["path"], "nested/a.bin")
            self.assertEqual(rows[0]["bytes"], 5)
            self.assertEqual(rows[0]["sha256"], digest(root / "nested" / "a.bin"))


if __name__ == "__main__":
    unittest.main()
