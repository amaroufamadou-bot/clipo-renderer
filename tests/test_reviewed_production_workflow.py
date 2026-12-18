import unittest
from pathlib import Path


class ReviewedProductionWorkflowTests(unittest.TestCase):
    def test_workflow_uses_real_github_expressions(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/reviewed-topic-production.yml").read_text(encoding="utf-8")
        self.assertIn("${{ github.event.issue.number }}", workflow)
        self.assertIn("${{ github.event_path }}", workflow)
        self.assertIn("${{ github.token }}", workflow)
        self.assertNotIn("\\${{", workflow)

    def test_workflow_keeps_final_human_gate_and_never_uploads(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/reviewed-topic-production.yml").read_text(encoding="utf-8")
        self.assertIn("production-approved", workflow)
        self.assertIn("prepare_production_issue.py", workflow)
        self.assertIn("monetization", workflow.lower())
        self.assertIn("NOT PUBLISHED", workflow)
        self.assertIn("Watch the complete video", workflow)
        self.assertNotIn("youtube-upload", workflow.lower())


if __name__ == "__main__":
    unittest.main()
