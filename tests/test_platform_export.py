import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.platform_export import build_package, validate_inputs


class PlatformExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.video = self.root / "source.mp4"
        self.video.write_bytes(b"test video bytes")
        self.subtitles = self.root / "captions.srt"
        self.subtitles.write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nBonjour le monde.\n",
            encoding="utf-8",
        )
        self.output = self.root / "exports"

    def tearDown(self):
        self.temp.cleanup()

    def fake_probe(self, path):
        return {
            "duration_seconds": 42.0,
            "width": 1080,
            "height": 1920,
            "video_codec": "h264",
            "audio_codec": "aac",
            "frame_rate": "30/1",
        }

    @patch("scripts.platform_export.probe_video")
    def test_builds_seven_review_only_platform_packages(self, probe):
        probe.side_effect = self.fake_probe
        manifest = build_package(
            self.video, self.subtitles, self.output,
            "Construire son avenir", "Trois décisions concrètes pour mieux gérer son argent.",
            ["finance", "#budget", "wealth_factory"], "Contenu éducatif.",
        )
        self.assertEqual(set(manifest["platforms"]), {"youtube_shorts", "tiktok", "instagram_reels", "facebook_reels", "pinterest_video", "snapchat_spotlight", "linkedin_video"})
        self.assertEqual(manifest["upload_status"], "NOT_UPLOADED")
        for platform in manifest["platforms"]:
            folder = self.output / platform
            self.assertTrue((folder / "video.mp4").is_file())
            self.assertTrue((folder / "captions.srt").is_file())
            metadata_file = next(folder.glob("*.json"))
            metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
            self.assertEqual(metadata["subtitles_sha256"], manifest["source_subtitles_sha256"])
            self.assertEqual(metadata["subtitle_cue_count"], 1)
            self.assertEqual(metadata["upload_status"], "NOT_UPLOADED")
            self.assertTrue(metadata["human_review_required"])
            self.assertIn("Contenu éducatif.", metadata["caption"])
        self.assertTrue((self.output / "export-manifest.json").is_file())

    @patch("scripts.platform_export.probe_video")
    def test_rejects_empty_or_malformed_srt(self, probe):
        probe.return_value = self.fake_probe(self.video)
        self.subtitles.write_text("", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "empty"):
            validate_inputs(self.video, self.subtitles, "Title", "Caption", [], self.output)
        self.subtitles.write_text("1\nnot-a-time-range\nBonjour\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "valid SRT cue"):
            validate_inputs(self.video, self.subtitles, "Title", "Caption", [], self.output)

    @patch("scripts.platform_export.probe_video")
    def test_rejects_landscape_and_non_h264(self, probe):
        probe.return_value = {**self.fake_probe(self.video), "width": 1920, "height": 1080}
        with self.assertRaisesRegex(ValueError, "portrait"):
            validate_inputs(self.video, self.subtitles, "Title", "Caption", [], self.output)
        probe.return_value = {**self.fake_probe(self.video), "video_codec": "hevc"}
        with self.assertRaisesRegex(ValueError, "H.264"):
            validate_inputs(self.video, self.subtitles, "Title", "Caption", [], self.output)

    @patch("scripts.platform_export.probe_video")
    def test_builds_landscape_long_form_packages(self, probe):
        probe.return_value = {
            **self.fake_probe(self.video),
            "width": 1920,
            "height": 1080,
        }
        manifest = build_package(
            self.video, self.subtitles, self.output,
            "Analyse économique", "Une analyse approfondie.",
            ["economie"], "Contenu éducatif.", aspect="landscape",
        )
        self.assertEqual(
            set(manifest["platforms"]),
            {"youtube_video", "facebook_video", "linkedin_video"},
        )
        self.assertEqual(manifest["technical_profile"]["aspect"], "landscape")
        self.assertEqual(manifest["upload_status"], "NOT_UPLOADED")
        for platform in manifest["platforms"]:
            folder = self.output / platform
            self.assertTrue((folder / "video.mp4").is_file())
            self.assertTrue((folder / "captions.srt").is_file())
            metadata_file = next(folder.glob("*.json"))
            metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
            self.assertEqual(metadata["technical_profile"]["aspect"], "landscape")
            self.assertEqual(metadata["upload_status"], "NOT_UPLOADED")
            self.assertTrue(metadata["human_review_required"])

    @patch("scripts.platform_export.probe_video")
    def test_rejects_invalid_hashtags_and_excessive_count(self, probe):
        probe.return_value = self.fake_probe(self.video)
        with self.assertRaisesRegex(ValueError, "Hashtags"):
            validate_inputs(self.video, self.subtitles, "Title", "Caption", ["bad-tag!"], self.output)
        with self.assertRaisesRegex(ValueError, "10 hashtags"):
            validate_inputs(self.video, self.subtitles, "Title", "Caption", [f"tag{i}" for i in range(11)], self.output)

    @patch("scripts.platform_export.probe_video")
    def test_rejects_nonempty_output_directory(self, probe):
        probe.return_value = self.fake_probe(self.video)
        self.output.mkdir()
        (self.output / "keep.txt").write_text("do not overwrite")
        with self.assertRaisesRegex(ValueError, "never overwritten"):
            validate_inputs(self.video, self.subtitles, "Title", "Caption", [], self.output)

    def test_rejects_missing_inputs(self):
        with self.assertRaisesRegex(ValueError, "source MP4"):
            validate_inputs(self.root / "missing.mp4", self.subtitles, "Title", "Caption", [], self.output)


if __name__ == "__main__":
    unittest.main()
