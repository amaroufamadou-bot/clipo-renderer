from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class PublicationPolicyTests(unittest.TestCase):
    def test_policy_declares_no_automatic_publication(self):
        policy = (ROOT / "PUBLICATION_POLICY.md").read_text(encoding="utf-8")
        self.assertIn("No workflow may make a video public", policy)
        self.assertIn("There is no automatic public-publication workflow", policy)

    def test_youtube_staging_is_human_gated_and_private_only(self):
        workflow = (ROOT / ".github/workflows/human-approved-youtube-upload.yml").read_text(encoding="utf-8")
        uploader = (ROOT / "scripts/youtube_private_upload.py").read_text(encoding="utf-8")
        self.assertIn("youtube-private-approved", workflow)
        self.assertIn("vars.WEALTH_FACTORY_APPROVER", workflow)
        self.assertIn("github.event.sender.login == vars.WEALTH_FACTORY_APPROVER", workflow)
        self.assertIn('"privacyStatus":"private"', uploader)
        self.assertIn('get("privacyStatus")!="private"', uploader)
        self.assertNotIn('"privacyStatus":"public"', uploader)
        self.assertNotIn('"privacyStatus":"unlisted"', uploader)

    def test_candidate_releases_remain_drafts(self):
        for path in (".github/workflows/render-video.yml", ".github/workflows/batch-render.yml"):
            workflow = (ROOT / path).read_text(encoding="utf-8")
            self.assertIn("draft: true", workflow, path)

if __name__ == "__main__":
    unittest.main()
