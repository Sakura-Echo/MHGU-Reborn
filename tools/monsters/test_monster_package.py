import json, tempfile, unittest
from pathlib import Path
from monster_package import inventory


class MonsterPackageTests(unittest.TestCase):
    def test_complete_package_is_reviewable_and_hashed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "monster.json").write_text(
                json.dumps(
                    {
                        "id": "em080_00",
                        "model": "model.arc",
                        "textures": ["body.tex"],
                        "materials": ["body"],
                        "skeleton": "native",
                    }
                ),
                encoding="utf-8",
            )
            (root / "model.arc").write_bytes(b"synthetic model")
            result = inventory(root)
            self.assertTrue(result["ready_for_review"])
            self.assertEqual(result["missing_components"], [])
            self.assertEqual(result["files"][0]["path"], "model.arc")
            self.assertEqual(len(result["files"][0]["sha256"]), 64)

    def test_missing_materials_is_reported_without_guessing(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "monster.json").write_text(
                json.dumps(
                    {
                        "id": "em000_00",
                        "model": "model.arc",
                        "textures": ["body.tex"],
                        "skeleton": "native",
                    }
                ),
                encoding="utf-8",
            )
            result = inventory(root)
            self.assertFalse(result["ready_for_review"])
            self.assertEqual(result["missing_components"], ["materials"])
