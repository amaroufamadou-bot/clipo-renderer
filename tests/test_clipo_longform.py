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

    def test_probe_requires_both_audio_and_video_streams(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "missing.mp4"
            path.write_bytes(b"")
            with self.assertRaises(Exception):
                MODULE.probe(path)


if __name__ == "__main__":
    unittest.main()
