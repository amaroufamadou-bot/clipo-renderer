import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.clipo_release import (
    prepare_release, approve_release, validate_approval, upload_youtube_private
)


class FakeRequest:
    def __init__(self, response):
        self.response = response
    def next_chunk(self):
        return None, self.response


class FakeVideos:
    def __init__(self, response):
        self.response = response
        self.kwargs = None
    def insert(self, **kwargs):
        self.kwargs = kwargs
        return FakeRequest(self.response)


class FakeYouTube:
    def __init__(self, response):
        self._videos = FakeVideos(response)
    def videos(self):
        return self._videos


class ClipoReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.video = self.root / "source.mp4"
        self.srt = self.root / "source.srt"
        self.metadata = self.root / "metadata.json"
        self.release = self.root / "release"
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=1920x1080:r=24:d=3",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(self.video)
        ], capture_output=True, text=True, check=True)
        self.srt.write_text("1\n00:00:00,000 --> 00:00:02,000\nExemple de sous-titres lisibles.\n", encoding="utf-8")
        self.metadata.write_text(json.dumps({
            "title": "Clipo release QA", "description": "Review-only test upload.",
            "tags": ["clipo", "qa"], "made_for_kids": False, "contains_synthetic_media": True
        }), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def prepare(self):
        return prepare_release(self.video, self.srt, self.metadata, self.release)

    def approve(self):
        return approve_release(
            self.release, "QA Reviewer", "I_REVIEWED_VIDEO_AUDIO_SUBTITLES_RIGHTS_AND_FACTS",
            {"video": True, "audio": True, "subtitles": True, "rights": True, "facts": True}
        )

    def test_private_youtube_workflow_is_manual_and_requires_all_review_checks(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" /
                    "clipo-private-youtube-upload.yml").read_text(encoding="utf-8")
        for marker in ("workflow_dispatch", "artifact_run_id", "confirm_review",
                       "review_video", "review_audio", "review_subtitles", "review_rights", "review_facts",
                       "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN",
                       "upload-youtube-private", "no public upload is attempted"):
            with self.subTest(marker=marker):
                self.assertIn(marker, workflow)

    def test_release_cli_syntax_and_commands(self):
        root = Path(__file__).resolve().parents[1]
        syntax = subprocess.run(["python", "-m", "py_compile", "scripts/clipo_release.py"], cwd=root,
                                capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)
        help_result = subprocess.run(["python", "scripts/clipo_release.py", "--help"], cwd=root,
                                     capture_output=True, text=True)
        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        for command in ("prepare", "approve", "validate", "upload-youtube-private"):
            self.assertIn(command, help_result.stdout)

    def test_prepare_creates_pass_report_but_never_auto_approves(self):
        result = self.prepare()
        self.assertEqual(result["verification"]["status"], "PASS")
        approval = json.loads((self.release / "approval.json").read_text(encoding="utf-8"))
        self.assertFalse(approval["approved"])
        self.assertEqual(approval["privacy_status"], "private")
        self.assertEqual(approval["video_sha256"], result["verification"]["video_sha256"])

    def test_human_approval_requires_all_five_checks_and_exact_confirmation(self):
        self.prepare()
        with self.assertRaisesRegex(ValueError, "All five"):
            approve_release(self.release, "Reviewer", "I_REVIEWED_VIDEO_AUDIO_SUBTITLES_RIGHTS_AND_FACTS",
                            {"video": True, "audio": True, "subtitles": True, "rights": False, "facts": True})
        with self.assertRaisesRegex(ValueError, "Explicit"):
            approve_release(self.release, "Reviewer", "YES",
                            {"video": True, "audio": True, "subtitles": True, "rights": True, "facts": True})
        approved = self.approve()
        self.assertTrue(approved["approved"])
        self.assertEqual(approved["privacy_status"], "private")
        self.assertTrue(validate_approval(self.release)[1]["approved"])

    def test_metadata_or_subtitle_tampering_invalidates_approval(self):
        self.prepare()
        self.approve()
        (self.release / "subtitles.srt").write_text("tampered", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Subtitle SHA-256 mismatch"):
            validate_approval(self.release)

    def test_private_upload_adapter_hardcodes_private_and_records_receipt(self):
        self.prepare()
        self.approve()
        fake = FakeYouTube({"id": "yt-private-123", "status": {
            "privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True
        }})
        receipt = upload_youtube_private(self.release, fake, lambda path: str(path))
        self.assertEqual(receipt["privacy_status"], "private")
        self.assertEqual(fake.videos().kwargs["body"]["status"]["privacyStatus"], "private")
        self.assertIs(fake.videos().kwargs["notifySubscribers"], False)
        self.assertEqual(fake.videos().kwargs["body"]["status"]["containsSyntheticMedia"], True)
        self.assertTrue((self.release / "upload-receipt.json").is_file())

    def test_upload_is_blocked_without_human_approval(self):
        self.prepare()
        fake = FakeYouTube({"id": "not-uploaded", "status": {"privacyStatus": "private"}})
        with self.assertRaisesRegex(ValueError, "explicit human approval"):
            upload_youtube_private(self.release, fake, lambda path: str(path))


if __name__ == "__main__":
    unittest.main()
