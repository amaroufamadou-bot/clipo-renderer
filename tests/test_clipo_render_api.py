import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ClipoRenderApiTests(unittest.TestCase):
    def test_code_checks_do_not_cancel_previous_validation_runs(self):
        workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("group: clipo-ci-${{ github.run_id }}", workflow)
        self.assertIn("cancel-in-progress: false", workflow)

    def test_status_api_syntax_and_runtime(self):
        result = subprocess.run(["node", "--check", "api/clipo-render-status.js"],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        runtime = subprocess.run(["node", "tests/clipo_render_status_api_runtime.cjs"],
                                 cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(runtime.returncode, 0, runtime.stdout + runtime.stderr)
        self.assertIn("CLIPO_RENDER_STATUS_RUNTIME_OK", runtime.stdout)

    def test_render_api_creates_scoped_upload_grant_and_job_reference(self):
        source = (ROOT / "api" / "clipo-render.js").read_text(encoding="utf-8")
        for marker in ("object/upload/sign/artifacts/", "storage_token: uploadGrant.token",
                       "clipo_job_id: jobId", "storage_path: artifactPath",
                       'status: "queued"', "crypto.randomUUID"):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)

    def test_render_status_is_member_scoped_and_checks_private_mp4(self):
        source = (ROOT / "api" / "clipo-render-status.js").read_text(encoding="utf-8")
        for marker in ("workspace_members", "projects?select=id",
                       "actions/workflows/", "object/authenticated/artifacts/",
                       "object/sign/artifacts/", "/rest/v1/assets?on_conflict=id",
                       "assetRegistered", 'status: "ready"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)

    def test_api_javascript_syntax(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed")
        result = subprocess.run(
            [node, "--check", str(ROOT / "api" / "clipo-render.js")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_dispatch_requires_supabase_membership_and_server_secret(self):
        source = (ROOT / "api" / "clipo-render.js").read_text(encoding="utf-8")
        self.assertIn("/auth/v1/user", source)
        self.assertIn("workspace_members", source)
        self.assertIn('["owner", "admin", "editor"].includes(memberships[0].role)', source)
        self.assertIn("projects?select=id", source)
        self.assertIn("process.env.CLIPO_GITHUB_TOKEN", source)
        self.assertIn('Authorization: "Bearer " + githubToken', source)
        self.assertNotIn("CLIPO_ACCESS_KEY", source)

    def test_dispatch_never_accepts_arbitrary_workflow_or_branch(self):
        source = (ROOT / "api" / "clipo-render.js").read_text(encoding="utf-8")
        self.assertIn('const WORKFLOW = "clipo-studio-export-render.yml"', source)
        self.assertIn('const BRANCH = "clipo-saas-shell"', source)
        self.assertNotIn("body.workflow", source)
        self.assertNotIn("body.branch", source)

    def test_studio_passes_current_brief_and_supabase_session(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="renderCloud"', source)
        self.assertIn('const endpoint=isLong?"/api/clipo-longform":"/api/clipo-render"', source)
        self.assertIn("const requestBody=isLong?", source)
        self.assertIn('"Authorization":"Bearer "+data.session.access_token', source)
        self.assertIn("workspaceId:cloudWorkspace.id,projectId,brief:payload", source)

    def test_music_transfer_is_workspace_scoped_and_server_signed(self):
        source = (ROOT / "api" / "clipo-render.js").read_text(encoding="utf-8")
        self.assertIn("/storage/v1/object/sign/media/", source)
        self.assertIn("expiresIn: 7200", source)
        self.assertIn("asset.storagePath", source)
        self.assertIn("20 * 1024 * 1024", source)
        self.assertIn("signedUrl.origin !== new URL(base).origin", source)
        self.assertIn("brief.musicAsset.signedUrl", source)

    def test_studio_passes_only_cloud_music_assets_to_render_api(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("selectedMusic.storagePath", source)
        self.assertIn("musicAsset:selectedMusic?", source)
        self.assertIn("selectedMusic.cloud", source)
        self.assertIn("Réimporte-la dans la bibliothèque cloud", source)

    def test_concurrent_users_do_not_cancel_each_others_studio_renders(self):
        source = (ROOT / ".github" / "workflows" / "clipo-studio-export-render.yml").read_text(encoding="utf-8")
        self.assertIn("group: clipo-studio-export-render-${{ github.run_id }}", source)
        self.assertIn("cancel-in-progress: false", source)

    def test_short_renderer_uses_project_brand_and_prompt_matched_licensed_photos(self):
        prepare = (ROOT / "scripts" / "prepare_clipo_export.py").read_text(encoding="utf-8")
        renderer = (ROOT / "render.py").read_text(encoding="utf-8")
        for marker in ('"Motion design éditorial": "editorial"',
                       '"Documentaire / archives": "navy-gold"',
                       '"Minimaliste typographique": "terminal"',
                       '"CLIPO_BRAND_NAME": payload["brand_name"]',
                       '"CLIPO_USE_WEALTH_FACTORY_MASCOT"', '"CLIPO_GENERIC_VISUALS"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, prepare)
        for marker in ("def brand_name()", "def fetch_licensed_photo(phrase,folder,index,context=\"\",visual_prompt=\"\")",
                       "minimum_matches=2", "LicenseShortName", "fetch_licensed_photo(phrase,photo_dir,i,visual_context,visual_prompt)",
                       "Original neutral editorial figures"):
            with self.subTest(marker=marker):
                self.assertIn(marker, renderer)

    def test_short_workflow_uploads_verified_mp4_to_private_storage(self):
        workflow = (ROOT / ".github" / "workflows" / "clipo-studio-export-render.yml").read_text(encoding="utf-8")
        for marker in ("run-name: Clipo Studio short", "Upload verified MP4 to private workspace storage",
                       "output/clipo-video.mp4", "storage_token", "object/upload/sign/artifacts/",
                       "retention-days: 7"):
            with self.subTest(marker=marker):
                self.assertIn(marker, workflow)

    def test_workflow_downloads_private_audio_without_redirects_and_caps_size(self):
        source = (ROOT / ".github" / "workflows" / "clipo-studio-export-render.yml").read_text(encoding="utf-8")
        self.assertIn("Download private Studio music asset", source)
        self.assertIn("NoRedirect", source)
        self.assertIn('endswith(".supabase.co")', source)
        self.assertIn("20 * 1024 * 1024", source)
        self.assertIn("CLIPO_MUSIC_PATH", source)

    def test_workflow_materializes_json_brief_before_renderer_validation(self):
        source = (ROOT / ".github" / "workflows" / "clipo-studio-export-render.yml").read_text(encoding="utf-8")
        self.assertIn("brief_json:", source)
        self.assertIn("Materialize secure Studio brief input", source)
        self.assertIn("output/clipo-brief.json", source)
        self.assertIn("prepare_clipo_export.py", source)


if __name__ == "__main__":
    unittest.main()
