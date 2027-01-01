import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("clipo_longform", ROOT / "scripts" / "clipo_longform.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


SENTENCE = " ".join(["analyse"] * 30) + "."


class ClipoLongformTests(unittest.TestCase):
    def script(self):
        return "\n".join(
            f"## Chapitre {chapter}\n" + " ".join([SENTENCE] * 5)
            for chapter in range(1, 4)
        )

    def test_parses_three_explicit_chapters_without_losing_words(self):
        chapters = MODULE.parse_chapters(self.script())
        self.assertEqual(len(chapters), 3)
        self.assertEqual([x["title"] for x in chapters], ["Chapitre 1", "Chapitre 2", "Chapitre 3"])
        self.assertEqual(sum(MODULE.count_narration_words(x["text"]) for x in chapters), 450)

    def test_creates_chapters_when_script_has_no_markdown_headings(self):
        chapters = MODULE.parse_chapters(" ".join([SENTENCE] * 15))
        self.assertGreaterEqual(len(chapters), 3)
        self.assertEqual(sum(MODULE.count_narration_words(x["text"]) for x in chapters), 450)

    def test_narration_chunks_preserve_every_word_and_sentence(self):
        chapters = MODULE.parse_chapters(self.script())
        for chapter in chapters:
            chunks = MODULE.narration_chunks(chapter["text"])
            self.assertTrue(chunks)
            self.assertEqual(
                sum(MODULE.count_narration_words(x) for x in chunks),
                MODULE.count_narration_words(chapter["text"]),
            )
            self.assertTrue(all(x.endswith(".") for x in chunks))

    def test_rejects_scripts_below_three_minute_minimum(self):
        with self.assertRaisesRegex(ValueError, "450–1500"):
            MODULE.parse_chapters(" ".join([SENTENCE] * 10))

    def test_longform_uses_licensed_commons_images_and_records_attribution(self):
        source = (ROOT / "scripts" / "clipo_longform.py").read_text(encoding="utf-8")
        for marker in ("fetch_licensed_photo", "chapter_photos", "visual_prompt=query",
                       "visual_credits", "credits.txt", "brand_name"):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)

    def test_draw_card_accepts_a_licensed_photo_and_client_brand(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            photo = root / "licensed-photo.jpg"
            output = root / "card.png"
            Image.new("RGB", (800, 600), (180, 90, 45)).save(photo, quality=92)
            MODULE.draw_card(output, "Budget et trésorerie", "Chapitre 1",
                             "Une explication simple et concrète.", 1, 1,
                             "editorial", photo, "Studio Démo")
            self.assertTrue(output.is_file())
            with Image.open(output) as image:
                self.assertEqual(image.size, (MODULE.WIDTH, MODULE.HEIGHT))

    def test_subtitle_timestamp_formatter_handles_hour_boundary(self):
        self.assertEqual(MODULE.stamp(3661.234), "01:01:01,234")

    def test_five_visual_styles_render_landscape_cards(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for style in ("editorial", "illustration", "archive", "storytelling", "minimal"):
                path = root / (style + ".png")
                MODULE.draw_card(path, "Clipo QA", "Chapitre test", "Une scène de démonstration éditoriale.", 1, 5, style)
                image = MODULE.Image.open(path)
                self.assertEqual(image.size, (1920, 1080))
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                MODULE.draw_card(root / "bad.png", "Clipo", "Test", "Texte", 1, 1, "unknown")

    def test_vtt_chapters_and_contact_sheet_are_generated(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            srt = root / "subtitles.srt"
            srt.write_text("1\n00:00:00,000 --> 00:00:02,000\nBonjour le monde.\n\n2\n00:00:02,000 --> 00:00:04,000\nDeuxième scène.\n", encoding="utf-8")
            vtt = root / "subtitles.vtt"
            self.assertEqual(MODULE.write_vtt(srt, vtt), 2)
            self.assertTrue(vtt.read_text(encoding="utf-8").startswith("WEBVTT\n"))
            self.assertIn("00:00:00.000 --> 00:00:02.000", vtt.read_text(encoding="utf-8"))
            chapters = [{"title": "Introduction", "start_seconds": 0.0},
                        {"title": "Conclusion", "start_seconds": 125.8}]
            chapters_path = root / "chapters.txt"
            MODULE.write_chapters(chapters, chapters_path)
            self.assertEqual(chapters_path.read_text(encoding="utf-8").splitlines(),
                             ["00:00:00 Introduction", "00:02:05 Conclusion"])
            images = []
            for index in range(3):
                path = root / f"scene-{index}.png"
                MODULE.draw_card(path, "Clipo", "Chapitre", "Exemple de scène.", index + 1, 3)
                images.append(path)
            contact = root / "contact-sheet.jpg"
            MODULE.create_contact_sheet(images, contact, "Clipo QA")
            self.assertTrue(contact.is_file())
            self.assertGreater(contact.stat().st_size, 1000)

    def test_probe_requires_both_audio_and_video_streams(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "missing.mp4"
            path.write_bytes(b"")
            with self.assertRaises(Exception):
                MODULE.probe(path)


if __name__ == "__main__":
    unittest.main()
