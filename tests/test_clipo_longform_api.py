import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ClipoLongformApiTests(unittest.TestCase):
    def test_api_javascript_syntax(self):
        result = subprocess.run(["node", "--check", "api/clipo-longform.js"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_longform_api_is_workspace_scoped_and_server_dispatched(self):
        source = (ROOT / "api" / "clipo-longform.js").read_text(encoding="utf-8")
        for marker in ("workspace_members", '["owner", "admin", "editor"].includes(memberships[0].role)', "projects?select=id", "checkRenderCapacity", "workspaceActive >= 2", "globalActive >= 12", "workspace_id: workspaceId", "CLIPO_GITHUB_TOKEN",
                       "clipo-longform-render.yml", "script_text", "MAX_SCRIPT_BYTES", "voiceDirection", "visualStyle", "brandName", "brand_name",
                       "words < 450 || words > 1500", "Authorization: \"Bearer \" + githubToken"):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)

    def test_runtime_auth_validation_and_dispatch(self):
        result = subprocess.run(["node", "tests/clipo_longform_api_runtime.cjs"], cwd=ROOT,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("CLIPO_LONGFORM_API_RUNTIME_OK", result.stdout)

    def test_concurrent_users_do_not_cancel_each_others_longform_renders(self):
        workflow = (ROOT / ".github" / "workflows" / "clipo-longform-render.yml").read_text(encoding="utf-8")
        self.assertIn("group: clipo-longform-${{ github.run_id }}", workflow)
        self.assertIn("cancel-in-progress: false", workflow)

    def test_longform_dispatch_creates_scoped_upload_grant(self):
        source = (ROOT / "api" / "clipo-longform.js").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "clipo-longform-render.yml").read_text(encoding="utf-8")
        for marker in ("object/upload/sign/artifacts/", "storage_token: uploadGrant.token",
                       "clipo_job_id: jobId", "storage_path: artifactPath", 'status: "queued"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)
        for marker in ("run-name: Clipo Studio long", "brand_name:", "CLIPO_BRAND_NAME=", "Upload verified MP4 to private workspace storage",
                       "output/longform/clipo-longform.mp4", "storage_token", "object/upload/sign/artifacts/"):
            with self.subTest(marker=marker):
                self.assertIn(marker, workflow)

    def test_workflow_only_uploads_private_review_artifacts(self):
        workflow = (ROOT / ".github" / "workflows" / "clipo-longform-render.yml").read_text(encoding="utf-8")
        for marker in ("workflow_dispatch", "script_text", "clipo_longform.py",
                       "clipo-longform-private-review", "retention-days: 7", "subtitles.vtt", "chapters.txt", "verification-report.json", "verification-contact-sheet.jpg", "approval.json",
                       "No social platform is connected or published"):
            with self.subTest(marker=marker):
                self.assertIn(marker, workflow)


if __name__ == "__main__":
    unittest.main()
