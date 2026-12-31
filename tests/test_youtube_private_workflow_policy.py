from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "human-approved-youtube-upload.yml"
UPLOADER = ROOT / "scripts" / "youtube_private_upload.py"


class YouTubePrivateWorkflowPolicyTests(unittest.TestCase):
    def test_workflow_requires_exact_human_approval_and_open_review_issue(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("types: [labeled]", workflow)
        self.assertIn("github.event.label.name == 'youtube-private-approved'", workflow)
        self.assertIn("github.event.issue.state == 'open'", workflow)
        self.assertIn("github.event.sender.login == vars.WEALTH_FACTORY_APPROVER", workflow)
        self.assertIn("vars.WEALTH_FACTORY_APPROVER != ''", workflow)

    def test_workflow_only_accepts_successful_wealth_factory_artifacts(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('d.get("workflowName") == "Wealth Factory cloud production"', workflow)
        self.assertIn('conclusion")', workflow)
        self.assertIn('assert d.get("conclusion") == "success"', workflow)
        self.assertIn('gh run download "$RUN_ID" -n "$ARTIFACT"', workflow)

    def test_upload_code_forces_private_and_checks_youtube_confirmation(self):
        uploader = UPLOADER.read_text(encoding="utf-8")
        self.assertIn('"privacyStatus":"private"', uploader)
        self.assertIn('get("privacyStatus")!="private"', uploader)
        self.assertIn('https://www.googleapis.com/auth/youtube.upload', uploader)
        self.assertIn('"PRIVATE — not publicly published"', uploader)

    def test_workflow_does_not_run_on_push_or_schedule(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("\n  push:", workflow)
        self.assertNotIn("\n  schedule:", workflow)


if __name__ == "__main__":
    unittest.main()
