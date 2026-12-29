import tempfile
import unittest
from pathlib import Path

from scripts.regenerate_scene import safe_asset, validate_regeneration_mode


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

    def test_symlink_cannot_escape_episode_folder(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            folder = Path(tmp)
            external = Path(outside) / "secret.wav"
            external.write_bytes(b"not an episode asset")
            (folder / "linked.wav").symlink_to(external)
            with self.assertRaises(ValueError):
                safe_asset(folder, "linked.wav")

    def test_semantic_mode_is_valid_without_external_image(self):
        validate_regeneration_mode(None, True)

    def test_visual_mode_is_valid_with_image(self):
        validate_regeneration_mode(Path("replacement.png"), False)

    def test_both_modes_are_rejected(self):
        with self.assertRaises(ValueError):
            validate_regeneration_mode(Path("replacement.png"), True)

    def test_missing_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_regeneration_mode(None, False)

    def test_missing_asset_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                safe_asset(Path(tmp), "missing.wav")


if __name__ == "__main__":
    unittest.main()
