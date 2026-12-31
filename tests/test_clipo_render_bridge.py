import json
import tempfile
import unittest
from pathlib import Path

from scripts.prepare_clipo_export import load_export


ROOT = Path(__file__).resolve().parents[1]


class ClipoRenderBridgeTests(unittest.TestCase):
    def test_smoke_export_compiles_into_validated_renderer_inputs(self):
        payload = load_export(ROOT / "tests" / "clipo-render-smoke.json")
        self.assertEqual(payload["voice"], "documentary")
        self.assertEqual(payload["style"], "explainer-2d")
        self.assertEqual(len(payload["scenes"]), 3)
        self.assertIn("revenus réellement disponibles", payload["script"])
        self.assertEqual(payload["music_gain"], 0.018)
        self.assertEqual(payload["scenes"][1]["transition"], "slide")
        self.assertTrue(payload["scenes"][2]["visualPrompt"])

    def test_rejects_long_format_until_long_form_adapter_exists(self):
        source = json.loads((ROOT / "tests" / "clipo-render-smoke.json").read_text(encoding="utf-8"))
        source["format"] = "long"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "brief.json"
            path.write_text(json.dumps(source), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "uniquement les briefs Short"):
                load_export(path)

    def test_rejects_unsupported_voice_and_music_gain(self):
        source = json.loads((ROOT / "tests" / "clipo-render-smoke.json").read_text(encoding="utf-8"))
        source["voice"] = "celebrity-clone"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "brief.json"
            path.write_text(json.dumps(source), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Direction vocale"):
                load_export(path)
        source["voice"] = "documentary"
        source["audioMix"]["musicGain"] = 80
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "brief.json"
            path.write_text(json.dumps(source), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "niveau musical"):
                load_export(path)


if __name__ == "__main__":
    unittest.main()
