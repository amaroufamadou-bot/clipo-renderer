import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.verify_video import validate_scene_manifest


class SceneManifestTests(unittest.TestCase):
    def make_scene(self, folder, scene_id="scene-001"):
        names = ("visual.jpg", "voice.wav", "clip.mp4")
        for name in names:
            (folder / name).write_bytes(b"asset")
        narration = "Une explication claire."
        return {
            "scene_id": scene_id,
            "narration": narration,
            "narration_sha256": hashlib.sha256(narration.encode("utf-8")).hexdigest(),
            "source_visual_file": names[0],
            "voice_file": names[1],
            "rendered_clip_file": names[2],
        }

    def test_valid_manifest_and_retained_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertTrue(ok, detail)

    def test_duplicate_scene_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            first = self.make_scene(folder, "scene-001")
            second = dict(first)
            ok, detail = validate_scene_manifest([first, second], 2, folder)
            self.assertFalse(ok)
            self.assertIn("unique", detail)

    def test_tampered_narration_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            scene["narration"] = "Texte modifié."
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("fingerprint", detail)

    def test_missing_scene_asset_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            (folder / "clip.mp4").unlink()
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("missing", detail)

    def test_safe_nested_visual_asset_path_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            (folder / "photos").mkdir()
            (folder / "visual.jpg").rename(folder / "photos" / "visual.jpg")
            scene["source_visual_file"] = "photos/visual.jpg"
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertTrue(ok, detail)

    def test_renderer_layout_paths_resolve_from_episode_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            work = folder / "work"
            work.mkdir()
            for name in ("photos/visual.jpg", "voice-001.wav", "clip-001.mp4"):
                asset = work / name
                asset.parent.mkdir(parents=True, exist_ok=True)
                asset.write_bytes(b"asset")
            narration = "Une explication claire."
            scene = {
                "scene_id": "scene-001",
                "narration": narration,
                "narration_sha256": hashlib.sha256(narration.encode("utf-8")).hexdigest(),
                "source_visual_file": "work/photos/visual.jpg",
                "voice_file": "work/voice-001.wav",
                "rendered_clip_file": "work/clip-001.mp4",
            }
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertTrue(ok, detail)

    def test_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            scene["voice_file"] = "../voice.wav"
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("unsafe", detail)


if __name__ == "__main__":
    unittest.main()
