import json
import re
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class ClipoProductSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")

    def test_product_information_architecture_is_present(self):
        for label in ("Vue d'ensemble", "Créer une vidéo", "Studio de montage",
                      "Projets & séries", "Bibliothèque média", "Calendrier éditorial",
                      "Publication", "Paramètres"):
            with self.subTest(label=label):
                self.assertIn(label, self.html)

    def test_core_workflows_have_real_interaction_handlers(self):
        for marker in ('addEventListener("submit"', 'addEventListener("change"',
                       'addEventListener("click"', "indexedDB.open",
                       "createObjectURL", "exportSrt", "importSrt"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_studio_scene_editor_persists_timing_visuals_and_transitions(self):
        for marker in ('data-duration=', 'data-visual=', 'data-transition=',
                       'data-duplicate=', 'data-delete=', 'visualPrompt',
                       'scene.visualPrompt||""', 'transition:["cut","fade","dissolve","slide"].includes(scene.transition)',
                       'duration_seconds:Math.max(1,Math.min(180,Number(scene.duration)||5))'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_studio_audio_preview_selects_and_persists_music_track(self):
        for marker in ('id="musicTrack"', 'id="musicGain"', 'id="musicPreview"',
                       'resolveAssetUrl(asset)', 'audio.play().catch',
                       'audioMix:state.audioMix', 'audio.pause()', 'audio.loop=true',
                       'transférée de façon temporaire et sécurisée', 'selectedMusic.storagePath'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_source_grounded_script_offers_multiple_safe_hook_structures(self):
        for marker in ('id="hookStyle"', 'value="question"', 'value="contrast"',
                       'value="scenario"', 'function buildHookVariants',
                       'Que disent réellement les sources sur ',
                       "Entre ce que l'on croit savoir sur ",
                       'Avant de prendre une décision sur ',
                       'hook:v.hook||v.title||""'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_product_is_honest_about_unimplemented_saas_services(self):
        for marker in ("facturation", "publication native",
                       "moteur de rendu indisponible",
                       "data.issues||[]"):
            with self.subTest(marker=marker):
                self.assertIn(marker.lower(), self.html.lower())

    def test_new_workspaces_get_a_first_project_and_render_metrics(self):
        for marker in ('if(!projects?.length)', 'const firstProject={id:crypto.randomUUID()',
                       'id="statRenders"', 'id="statReadyRenders"',
                       'state.renderJobs.filter(job=>job.status==="ready")',
                       'renderJobs.slice(0,3)'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_studio_persists_render_history_and_downloads_private_mp4(self):
        for marker in ('id="renderJobsList"', 'id="refreshRenderJobs"',
                       '/api/clipo-render-status?', 'function pollRenderJob(job)',
                       'function refreshRenderJobs(force=false)', 'downloadUrl=result.downloadUrl',
                       'renderJobs:(state.renderJobs||[]).filter(job=>job.videoId===v.id)',
                       'state.renderJobs=(briefs||[]).flatMap'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_longform_mode_uses_private_16x9_render_endpoint(self):
        for marker in ('value="180">3 minutes', 'value="600">10 minutes',
                       'Le moteur long format produit un MP4 16:9',
                       '"/api/clipo-longform"', '450||words>1500',
                       'voiceDirection:v.voice||"documentary"', 'visualStyles={"Motion design éditorial":"editorial"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_calendar_has_recurring_series_planning_and_ics_export(self):
        for marker in ('id="seriesPlanForm"', 'id="seriesTopics"', 'id="exportCalendar"',
                       'topics.length<3', 'PLANNED_NOT_REVIEWED',
                       'download("clipo-calendrier.ics"', 'STATUS:TENTATIVE',
                       'Aucun rendu ni publication'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_pwa_manifest_and_service_worker_are_registered(self):
        self.assertIn('rel="manifest" href="/manifest.webmanifest"', self.html)
        manifest = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "Clipo Studio")
        self.assertEqual(manifest["start_url"], "/")
        self.assertTrue((ROOT / "sw.js").exists())
        self.assertTrue((ROOT / "assets" / "clipo-icon.svg").exists())

    def test_pwa_install_experience_and_offline_cache(self):
        manifest = json.loads((ROOT / "manifest.webmanifest").read_text(encoding="utf-8"))
        icon_sizes = {icon.get("sizes") for icon in manifest.get("icons", [])}
        self.assertIn("192x192", icon_sizes)
        self.assertIn("512x512", icon_sizes)
        for icon in manifest.get("icons", []):
            icon_path = ROOT / icon["src"].lstrip("/")
            self.assertTrue(icon_path.exists())
            if icon_path.suffix == ".svg":
                ET.parse(icon_path)
        for marker in ('id="installAppBtn"', 'id="installAppSettingsBtn"',
                       'id="pwaInstallStatus"', 'beforeinstallprompt',
                       'appinstalled', 'requestClipoInstall'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)
        sw = (ROOT / "sw.js").read_text(encoding="utf-8")
        for marker in ('clipo-studio-shell-v2', 'request.mode === "navigate"',
                       'const url = new URL(request.url)', 'caches.match("/")', 'startsWith("/api/")'):
            with self.subTest(marker=marker):
                self.assertIn(marker, sw)

    def test_live_service_readiness_endpoint_is_safe(self):
        api = (ROOT / "api" / "health.js").read_text(encoding="utf-8")
        for marker in ("CLIPO_GITHUB_TOKEN", "SUPABASE_PUBLISHABLE_KEY",
                       "rendering", "ready", 'req.method !== "GET"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, api)
        result = subprocess.run(["node", str(ROOT / "tests" / "clipo_health_api.cjs")],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_javascript_syntax(self):
        scripts = re.findall(r"<script>(.*?)</script>", self.html, flags=re.DOTALL)
        self.assertEqual(len(scripts), 1)
        result = subprocess.run(["node", "--check", "-"], input=scripts[0],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_cloud_auth_and_workspace_sync_are_wired(self):
        for marker in ("signInWithPassword", "auth.signUp", "create_workspace",
                       "syncCloudState", "workspace_members", "briefs", "scenes",
                       'storage.from("media").upload', "createSignedUrl"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_runtime_config_exposes_only_the_public_supabase_key(self):
        api = (ROOT / "api" / "config.js").read_text(encoding="utf-8")
        self.assertIn("SUPABASE_URL", api)
        self.assertIn("SUPABASE_PUBLISHABLE_KEY", api)
        self.assertIn("sb_publishable_", api)
        self.assertNotIn("SERVICE_ROLE", api.upper())
        self.assertNotIn("SUPABASE_SERVICE_KEY", api)
        self.assertIn('req.method !== "GET"', api)
        self.assertIn('Cache-Control', api)

    def test_runtime_config_handler_returns_only_public_values(self):
        script = r"""
const handler = require('./api/config.js');
process.env.SUPABASE_URL = 'https://example.supabase.co';
process.env.SUPABASE_PUBLISHABLE_KEY = 'sb_publishable_test';
const res = {
  headers: {}, setHeader(k, v) { this.headers[k] = v; },
  status(code) { this.code = code; return this; },
  json(body) { this.body = body; return this; }
};
handler({ method: 'GET' }, res);
if (res.code !== 200 || Object.keys(res.body).sort().join(',') !== 'publishableKey,url') process.exit(1);
if (res.body.publishableKey !== 'sb_publishable_test') process.exit(2);
const denied = { status(code) { this.code = code; return this; }, json(body) { this.body = body; return this; }, setHeader() {} };
handler({ method: 'POST' }, denied);
if (denied.code !== 405) process.exit(3);
"""
        result = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_module_bootstrap_javascript_syntax(self):
        scripts = re.findall(r'<script type="module">(.*?)</script>', self.html, flags=re.DOTALL)
        self.assertEqual(len(scripts), 1)
        result = subprocess.run(["node", "--check", "--input-type=module", "-"],
                                input=scripts[0], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_product_nomenclature_and_release_gates_exist(self):
        doc = (ROOT / "docs" / "CLIPO_PRODUCT_ARCHITECTURE.md").read_text(encoding="utf-8")
        for marker in ("Workspace", "Render job", "Artifact", "Usage ledger",
                       "Security and commercialization gates", "Acceptance policy"):
            with self.subTest(marker=marker):
                self.assertIn(marker, doc)


    def test_global_visual_refresh_has_responsive_product_design_tokens(self):
        for marker in ("--bg:#0b0d12", "--panel:#11151d", ".dashboardHero",
                       ".heroAside", ".heroWave", ".heroActions",
                       "@media(max-width:680px)", "prefers-reduced-motion",
                       "backdrop-filter:blur(20px)"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_dashboard_hero_is_semantic_and_keeps_primary_navigation_actions(self):
        for marker in ('class="pagehead dashboardHero"', "De l’idée au ",
                       "Démarrer une production", 'data-go="create"',
                       'data-go="studio"', 'aria-hidden="true"',
                       "BRIEF", "STORYBOARD", "EXPORT CONTRÔLÉ"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_mobile_navigation_dock_has_primary_destinations_and_accessible_label(self):
        for marker in ('class="mobileDock"', 'aria-label="Navigation principale"',
                       'data-go="overview"', 'data-go="create"',
                       'data-go="studio"', 'data-go="library"',
                       'mobileDock button.active', 'padding-bottom:100px'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

    def test_visual_refresh_preserves_existing_application_entry_points(self):
        for marker in ('id="page-overview"', 'id="page-create"',
                       'id="page-studio"', 'id="page-projects"',
                       'id="page-library"', 'id="page-calendar"',
                       'id="page-publish"', 'id="page-settings"',
                       'id="briefForm"', 'id="sceneList"',
                       'id="renderCloud"', 'id="assetList"',
                       'id="authOverlay"'):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.html)

if __name__ == "__main__":
    unittest.main()
