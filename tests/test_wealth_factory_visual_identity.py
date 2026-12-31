"""Ensure every active Wealth Factory episode uses the canonical visual identity."""
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WEALTH_FACTORY_BRIEFS = (
    "episodes/06-filet-securite-2027/brief.json",
    "episodes/04-chiffre-affaires-benefice/brief.json",
    "episodes/3-indicateurs-marches-financiers-2027/brief.json",
    "episodes/resolutions-financieres-2027/brief.json",
    "episodes/3-erreurs-construction-epargne-2027/brief.json",
)


class WealthFactoryVisualIdentityTests(unittest.TestCase):
    def test_all_active_episodes_use_explainer_2d(self):
        for relative_path in WEALTH_FACTORY_BRIEFS:
            with self.subTest(brief=relative_path):
                brief = json.loads((ROOT / relative_path).read_text(encoding="utf-8"))
                self.assertEqual(brief.get("style"), "explainer-2d")

    def test_cloud_production_is_not_triggered_by_code_pushes(self):
        workflow = (ROOT / ".github/workflows/wealth-factory-cloud.yml").read_text(encoding="utf-8")
        triggers = workflow.split("permissions:", 1)[0]
        self.assertIn("workflow_dispatch:", triggers)
        self.assertIn("issues:", triggers)
        self.assertNotRegex(triggers, r"(?m)^  push:")
        self.assertNotIn("github.event_name == 'push'", workflow)


if __name__ == "__main__":
    unittest.main()
