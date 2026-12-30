import tempfile
import unittest
from pathlib import Path

from scripts.scene_editor import parse_multipart, render_page


class SceneEditorTests(unittest.TestCase):
    def make_episode(self, folder):
        (folder / "subtitles.srt").write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nBonjour\n", encoding="utf-8"
        )
        (folder / "subtitles.ass").write_text("[Script Info]\n", encoding="utf-8")
        work = folder / "work"
        work.mkdir()
        for name in ("visual.jpg", "voice.wav", "clip.mp4"):
            (work / name).write_bytes(b"asset")
        metadata = {
            "title": "<script>alert(1)</script>",
            "scenes": 1,
            "scene_manifest": [{
                "scene_id": "scene-001",
                "scene": 1,
                "role": "EXPLICATION",
                "narration": "Construire son filet de sécurité.",
                "duration_seconds": 1.0,
                "source_visual_file": "work/visual.jpg",
                "voice_file": "work/voice.wav",
                "rendered_clip_file": "work/clip.mp4",
            }],
        }
        import json
        (folder / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")

    def test_editor_page_lists_scenes_and_escapes_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.make_episode(folder)
            page = render_page(folder)
            self.assertIn("scene-001", page)
            self.assertIn("Construire son filet de sécurité.", page)
            self.assertIn("&lt;script&gt;", page)
            self.assertNotIn("<script>alert(1)</script>", page)
            self.assertIn("/regenerate", page)
            self.assertIn("/export", page)
            self.assertIn("Préparer les exports multiplateformes", page)
            self.assertIn("Générer les 3 packs de livraison", page)
            self.assertIn("Rien n'est envoyé ni publié.", page)

    def test_multipart_parser_reads_fields_and_image(self):
        boundary = "scene-editor-boundary"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="scene_id"\r\n\r\n'
            "scene-001\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="mode"\r\n\r\n'
            "visual\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="visual"; filename="replacement.png"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode("ascii") + b"PNGDATA" + f"\r\n--{boundary}--\r\n".encode("ascii")
        fields, upload = parse_multipart(f"multipart/form-data; boundary={boundary}", body)
        self.assertEqual(fields, {"scene_id": "scene-001", "mode": "visual"})
        self.assertEqual(upload, ("replacement.png", b"PNGDATA"))

    def test_multipart_parser_rejects_non_multipart(self):
        with self.assertRaises(ValueError):
            parse_multipart("application/json", b"{}")

    def test_multipart_parser_enforces_upload_limit(self):
        with self.assertRaises(ValueError):
            parse_multipart("multipart/form-data; boundary=x", b"x" * (20 * 1024 * 1024 + 1))


if __name__ == "__main__":
    unittest.main()
