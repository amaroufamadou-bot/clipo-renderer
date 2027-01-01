import ast
import unittest
from pathlib import Path


class MultivoiceIdentitySafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = Path("render.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)

    def test_audio_assembly_never_crossfades_speakers(self):
        node = next(n for n in self.tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and n.name == "assemble_crossfaded_master")
        segment = ast.get_source_segment(self.source, node)
        self.assertIn("concat=n=", segment)
        self.assertNotIn("acrossfade", segment.lower())

    def test_multivoice_video_uses_zero_transition(self):
        self.assertIn("transition=0.0 if multi_voice else 0.24", self.source)

    def test_student_hustler_benjamin_guard_remains(self):
        self.assertIn("Student Hustler / Benjamin", self.source)
        self.assertIn("voice-benjamin-continuous.wav", self.source)


if __name__ == "__main__":
    unittest.main()
