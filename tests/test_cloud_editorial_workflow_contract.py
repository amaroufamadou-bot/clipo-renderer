import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CloudEditorialWorkflowContractTests(unittest.TestCase):
    def test_scout_workflow_is_scheduled_and_manual(self):
        workflow = (ROOT / ".github/workflows/editorial-scout.yml").read_text(encoding="utf-8")
        self.assertIn("schedule:", workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("scripts/scout_to_github_issues.py", workflow)
        self.assertIn("research-approved", workflow)

    def test_approved_topic_workflow_keeps_human_selection_gate(self):
        workflow = (ROOT / ".github/workflows/approved-topic-draft.yml").read_text(encoding="utf-8")
        self.assertIn("research-approved", workflow)
        self.assertIn("prepare_candidate_issue.py", workflow)
        self.assertIn("research_candidate.py", workflow)
        self.assertIn("draft_with_local_model.py", workflow)
        self.assertIn("upload-artifact@v4", workflow)
        self.assertIn("create_draft_review_issue.py", workflow)

    def test_draft_workflow_does_not_render_or_publish(self):
        workflow = (ROOT / ".github/workflows/editorial-draft.yml").read_text(encoding="utf-8")
        self.assertIn("ollama pull qwen2.5:1.5b", workflow)
        self.assertIn("draft_with_local_model.py", workflow)
        self.assertIn("upload-artifact@v4", workflow)
        self.assertNotIn("run_local.py", workflow)
        self.assertNotIn("youtube", workflow.lower())
        self.assertIn("NOT PUBLISHABLE", workflow)


if __name__ == "__main__":
    unittest.main()
