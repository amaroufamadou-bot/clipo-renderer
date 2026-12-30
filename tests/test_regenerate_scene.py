import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.regenerate_scene import reassemble, safe_asset, validate_episode_assets, validate_regeneration_mode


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

    def test_episode_preflight_accepts_complete_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "subtitles.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nBonjour\n", encoding="utf-8")
            (folder / "subtitles.ass").write_text("[Script Info]\n", encoding="utf-8")
            work = folder / "work"
            work.mkdir()
            for name in ("voice.wav", "clip.mp4", "visual.jpg"):
                (work / name).write_bytes(b"asset")
            manifest = [{
                "scene_id": "scene-001", "duration_seconds": 1.0,
                "voice_file": "work/voice.wav",
                "rendered_clip_file": "work/clip.mp4",
                "source_visual_file": "work/visual.jpg",
            }]
            validate_episode_assets(folder, manifest)

    def test_episode_preflight_rejects_missing_caption_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                validate_episode_assets(folder, [{"duration_seconds": 1}])

    def test_episode_preflight_rejects_invalid_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "subtitles.srt").write_text("x", encoding="utf-8")
            (folder / "subtitles.ass").write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_episode_assets(folder, [{"duration_seconds": 0}])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg integration tools unavailable")
    def test_reassemble_two_real_clips_preserves_video_and_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            work = folder / "work"
            work.mkdir()
            manifest = []
            for index, color in enumerate(("0x102235", "0xF58B34"), 1):
                clip = work / f"clip-{index:03d}.mp4"
                subprocess.run([
                    "ffmpeg", "-y", "-f", "lavfi", "-i",
                    f"color=c={color}:s=320x240:r=30:d=0.8",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=0.8",
                    "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(clip),
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                manifest.append({
                    "scene_id": f"scene-{index:03d}",
                    "duration_seconds": 0.8,
                    "rendered_clip_file": f"work/clip-{index:03d}.mp4",
                })
            (folder / "subtitles.ass").write_text(
                "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n"
                "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
                "Style: Default,Arial,40,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,40,40,100,1\n"
                "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n",
                encoding="utf-8",
            )
            music = work / "original-music-bed.wav"
            subprocess.run([
                "ffmpeg", "-y", "-f", "lavfi", "-i", "sine=frequency=220:duration=1.5",
                "-c:a", "pcm_s16le", str(music),
            ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            output = reassemble(folder, manifest, music_gain=0.035, voice_gain=1.1)
            probe = subprocess.check_output([
                "ffprobe", "-v", "error", "-show_entries",
                "stream=codec_type,width,height", "-of", "json", str(output),
            ], text=True)
            streams = __import__("json").loads(probe)["streams"]
            self.assertTrue(any(x.get("codec_type") == "video" and x.get("width") == 1080 for x in streams))
            self.assertTrue(any(x.get("codec_type") == "audio" for x in streams))
            self.assertGreater(output.stat().st_size, 1000)

    def test_missing_asset_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                safe_asset(Path(tmp), "missing.wav")


if __name__ == "__main__":
    unittest.main()
