import re
import subprocess
import tempfile
import unittest
from pathlib import Path


class ClipoDashboardTests(unittest.TestCase):
    def test_dashboard_contains_real_local_media_and_project_workflows(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        for required in ("indexedDB.open", "createObjectURL", "parseSubs", "CHECKS", "github.com/amaroufamadou-bot/clipo-renderer/actions", "github.com/maroufamadou19-lab/leo-mia-horror/actions"):
            with self.subTest(required=required):
                self.assertIn(required, html)
        self.assertNotIn("statut simulé", html.lower())
        self.assertNotIn("aucun fichier vidéo n'est généré dans cette démo", html.lower())

    def test_browser_editor_can_correct_and_export_subtitles_and_apply_project_templates(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        for required in ("renderCueEditor", "saveCueEdits", "exportSrt", "applySceneTemplate", 'value="wealth"', 'value="ranked"', 'value="leo"'):
            with self.subTest(required=required):
                self.assertIn(required, html)

    def test_subtitle_parser_uses_real_newlines_and_srt_export_uses_line_breaks(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        self.assertIn(r"replace(/\\r/g", html)
        self.assertIn(r"split(/\\n\\s*\\n/)", html)
        self.assertIn(r').join("\\n\\n")+"\\n"', html)
        self.assertNotIn(r"replace(/\\\\r/g", html)

    def test_dashboard_javascript_passes_node_syntax_check(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.DOTALL)
        self.assertEqual(len(scripts), 1)
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "dashboard.js"
            script.write_text(scripts[0], encoding="utf-8")
            result = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
