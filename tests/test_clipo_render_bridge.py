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
        self.assertIn("Ton budget est un outil", payload["subtitles"])
        self.assertEqual(payload["scenes"][1]["transition"], "slide")
        self.assertTrue(payload["scenes"][2]["visualPrompt"])

    def test_all_four_voice_directions_survive_studio_export_validation(self):
        base = json.loads((ROOT / "tests" / "clipo-render-smoke.json").read_text(encoding="utf-8"))
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        renderer = (ROOT / "render.py").read_text(encoding="utf-8")
        for direction in ("documentary", "pedagogical", "dynamic", "neutral"):
            with self.subTest(direction=direction), tempfile.TemporaryDirectory() as directory:
                source = dict(base)
                source["voice"] = direction
                path = Path(directory) / "brief.json"
                path.write_text(json.dumps(source), encoding="utf-8")
                self.assertEqual(load_export(path)["voice"], direction)
                self.assertIn(f'<option value="{direction}">', html)
                self.assertIn(f'"{direction}":', renderer)
        self.assertIn('"CLIPO_VOICE_DIRECTION": payload["voice"]', (ROOT / "scripts" / "prepare_clipo_export.py").read_text(encoding="utf-8"))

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


    def test_browser_export_is_consumed_by_private_mp4_workflow(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        renderer = (ROOT / "render.py").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "clipo-studio-export-render.yml").read_text(encoding="utf-8")
        for marker in ("clipoExportVersion:1", "audioMix:", "musicAsset:asset?", 'subtitles:state.subtitles||""', "download(safeName,blob"):
            self.assertIn(marker, html)
        for marker in ("load_clipo_scene_plan", "visual_context=title", "resolve_music_gain", "build_audio_mix_filter", "sidechaincompress=threshold=0.02:ratio=8", "parse_clipo_subtitle_override", "CLIPO_SUBTITLE_OVERRIDE_PATH"):
            self.assertIn(marker, renderer)
        for marker in ("scripts/prepare_clipo_export.py", "python render.py", "python scripts/verify_video.py", "actions/upload-artifact@v4"):
            self.assertIn(marker, workflow)
        self.assertNotIn("softprops/action-gh-release", workflow)
        self.assertNotIn("youtube-upload", workflow.lower())

if __name__ == "__main__":
    unittest.main()
