import tempfile
import unittest
from pathlib import Path

from scripts.regenerate_scene import safe_asset


class RegenerateSceneTests(unittest.TestCase):
    def test_existing_nested_asset_is_resolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "photos").mkdir()
            asset = folder / "photos" / "scene.jpg"
            asset.write_bytes(b"image")
            self.assertEqual(safe_asset(folder, "photos/scene.jpg"), asset)

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with self.assertRaises(ValueError):
                safe_asset(folder, "../outside.jpg")

    def test_absolute_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                safe_asset(Path(tmp), "/etc/passwd")

    def test_missing_asset_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                safe_asset(Path(tmp), "missing.wav")


if __name__ == "__main__":
    unittest.main()
