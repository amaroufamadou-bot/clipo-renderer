import hashlib
import tempfile
import unittest
import wave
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

    def add_asset_fingerprints(self, folder, scene):
        for file_key, hash_key in (
            ("source_visual_file", "source_visual_sha256"),
            ("voice_file", "voice_sha256"),
            ("rendered_clip_file", "rendered_clip_sha256"),
        ):
            scene[hash_key] = hashlib.sha256((folder / scene[file_key]).read_bytes()).hexdigest()

    def add_source_metadata_fingerprint(self, scene):
        import json
        source = scene.get("source", {})
        payload = json.dumps(source, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        scene["source_metadata_sha256"] = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def test_source_metadata_fingerprint_matches_attribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            scene["source"] = {
                "title": "Household budget planning",
                "license": "CC BY 4.0",
                "source": "https://example.org/source",
                "artist": "Example Author",
            }
            self.add_source_metadata_fingerprint(scene)
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertTrue(ok, detail)

    def test_tampered_source_licence_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            scene["source"] = {
                "title": "Household budget planning",
                "license": "CC BY 4.0",
                "source": "https://example.org/source",
            }
            self.add_source_metadata_fingerprint(scene)
            scene["source"]["license"] = "Public Domain"
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("metadata fingerprint mismatch", detail)

    def test_scene_asset_fingerprints_match_retained_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            self.add_asset_fingerprints(folder, scene)
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertTrue(ok, detail)

    def test_tampered_scene_asset_is_rejected_by_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            self.add_asset_fingerprints(folder, scene)
            (folder / "clip.mp4").write_bytes(b"modified clip")
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("fingerprint mismatch", detail)

    def test_valid_manifest_and_retained_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertTrue(ok, detail)

    def write_voice_wav(self, path, seconds=1.0):
        with wave.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(22050)
            wav.writeframes(bytes([0, 0]) * int(22050 * seconds))

    def test_declared_voice_duration_matches_retained_wav(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            self.write_voice_wav(folder / "voice.wav", 1.0)
            scene["voice_duration_seconds"] = 1.0
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertTrue(ok, detail)
            self.assertIn("verified voice durations", detail)

    def test_voice_duration_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            self.write_voice_wav(folder / "voice.wav", 1.0)
            scene["voice_duration_seconds"] = 2.0
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("differs from manifest", detail)

    def test_unreadable_voice_wav_is_rejected_when_duration_declared(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            scene["voice_duration_seconds"] = 1.0
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("unreadable", detail)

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

    def test_symlink_escape_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            folder = Path(tmp)
            scene = self.make_scene(folder)
            external = Path(outside) / "external.wav"
            external.write_bytes(b"outside")
            (folder / "voice.wav").unlink()
            try:
                (folder / "voice.wav").symlink_to(external)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is not supported on this runner")
            ok, detail = validate_scene_manifest([scene], 1, folder)
            self.assertFalse(ok)
            self.assertIn("escapes", detail)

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
