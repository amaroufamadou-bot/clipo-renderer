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
        self.assertIn(r"replace(/\r/g", html)
        self.assertIn(r"split(/\n\s*\n/)", html)
        self.assertNotIn(r"replace(/\\r/g", html)

    def test_srt_parser_reads_real_srt_blocks_and_timestamps(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        parse_time = re.search(r"function parseTime\(t\)\{.*?\}", html).group(0)
        start = html.index("function parseSubs")
        end = html.index('\ndocument.getElementById("subtitleSelect")', start)
        parse_subs = html[start:end]
        script = parse_time + "\n" + parse_subs + r'''
const cues = parseSubs("1\n00:00:00,500 --> 00:00:02,000\nBonjour le monde.\n\n2\n00:00:02,100 --> 00:00:04,000\nDeuxième phrase.\n");
if (cues.length !== 2 || cues[0].text !== "Bonjour le monde." || Math.abs(cues[0].start - 0.5) > 0.001 || Math.abs(cues[1].end - 4) > 0.001) process.exit(1);
'''
        with tempfile.TemporaryDirectory() as folder:
            script_path = Path(folder) / "subtitle-parser-test.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_subtitle_export_validation_rejects_bad_timing_empty_text_and_overlaps(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        start = html.index("function validateCues")
        end = html.index("function saveCueEdits", start)
        function = html[start:end]
        script = function + r'''
const valid = [{start:0,end:2,text:"Bonjour"},{start:2,end:4,text:"Suite"}];
if (validateCues(valid) !== "") process.exit(1);
if (!validateCues([{start:-1,end:2,text:"Bonjour"}]).includes("horodatage invalide")) process.exit(2);
if (!validateCues([{start:2,end:2,text:"Bonjour"}]).includes("horodatage invalide")) process.exit(3);
if (!validateCues([{start:0,end:2,text:" " }]).includes("texte vide")) process.exit(4);
if (!validateCues([{start:0,end:3,text:"A"},{start:2,end:4,text:"B"}]).includes("chevauchement")) process.exit(5);
'''
        with tempfile.TemporaryDirectory() as folder:
            script_path = Path(folder) / "subtitle-validation-test.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_workspace_state_recovers_from_corrupt_or_partial_local_storage(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        start = html.index("function defaultWorkspaceState")
        end = html.index("\nlet storedWorkspace", start)
        helpers = html[start:end]
        script = helpers + r'''
const defaults = loadWorkspaceState("{");
if (!Array.isArray(defaults.assets) || !Array.isArray(defaults.scenes) || !defaults.subtitleEdits) process.exit(1);
const partial = loadWorkspaceState(JSON.stringify({assets:"broken",checks:[],notes:4,scenes:null,subtitleEdits:[]}));
if (!Array.isArray(partial.assets) || Object.keys(partial.checks).length || partial.notes !== "" || !Array.isArray(partial.scenes) || Object.keys(partial.subtitleEdits).length) process.exit(2);
const valid = loadWorkspaceState(JSON.stringify({assets:[{id:"a"}],notes:"review",subtitleEdits:{a:[]}}));
if (valid.assets.length !== 1 || valid.notes !== "review" || !Array.isArray(valid.subtitleEdits.a)) process.exit(3);
'''
        with tempfile.TemporaryDirectory() as folder:
            script_path = Path(folder) / "workspace-state-test.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_srt_serializer_emits_real_line_breaks(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        start = html.index("function stamp(")
        end = html.index("\nfunction exportSrt", start)
        helpers = html[start:end]
        script = helpers + r'''
const srt = serializeSrt([{start:0.5,end:2,text:"Bonjour"},{start:2.1,end:4,text:"Suite"}]);
if (srt.split(String.fromCharCode(10)).length !== 8) process.exit(1);
if (!srt.includes("00:00:00,500 --> 00:00:02,000")) process.exit(2);
if (srt.includes("\\n")) process.exit(3);
'''
        with tempfile.TemporaryDirectory() as folder:
            script_path = Path(folder) / "srt-serializer-test.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_workspace_backup_round_trip_preserves_local_media_references(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        start = html.index("function buildWorkspaceBackup")
        end = html.index("function exportWorkspaceBackup", start)
        helpers = html[start:end]
        state_start = html.index("function defaultWorkspaceState")
        state_end = html.index("\nlet storedWorkspace", state_start)
        state_helpers = html[state_start:state_end]
        script = state_helpers + "\n" + helpers + r'''
const current = {assets:[{id:"local-media"}],notes:"review",checks:{0:true},scenes:[{title:"Hook",time:"00:00"}],subtitleEdits:{a:[{start:0,end:1,text:"Hi"}]}};
const backup = buildWorkspaceBackup(current);
if (backup.format !== "clipo-workspace-settings" || backup.version !== 1) process.exit(1);
if (Object.prototype.hasOwnProperty.call(backup.workspace,"assets")) process.exit(2);
const restored = parseWorkspaceBackup(JSON.stringify(backup), current);
if (restored.assets[0].id !== "local-media" || restored.notes !== "review" || restored.scenes[0].title !== "Hook") process.exit(3);
if (!Array.isArray(restored.assets) || !restored.subtitleEdits.a || restored.subtitleEdits.a[0].text !== "Hi") process.exit(4);
let rejected = false; try { parseWorkspaceBackup(JSON.stringify({...backup,version:99}),current); } catch (e) { rejected = true; }
if (!rejected) process.exit(5);
rejected = false; try { parseWorkspaceBackup(JSON.stringify({...backup,workspace:{...backup.workspace,checks:[]}}),current); } catch (e) { rejected = true; }
if (!rejected) process.exit(6);
const sanitized = loadWorkspaceState(JSON.stringify({assets:"bad",checks:[],notes:4,scenes:null,subtitleEdits:[]}));
if (!Array.isArray(sanitized.assets) || Object.keys(sanitized.checks).length || sanitized.notes !== "" || !Array.isArray(sanitized.scenes) || Object.keys(sanitized.subtitleEdits).length) process.exit(7);
'''
        with tempfile.TemporaryDirectory() as folder:
            script_path = Path(folder) / "workspace-backup-test.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_library_exposes_project_assignment_for_each_asset(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-asset-project=', html)
        self.assertIn('Affecter ', html)
        self.assertIn('document.addEventListener("change"', html)

    def test_asset_project_reassignment_is_validated_and_rolls_back_on_save_failure(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        start = html.index("function setAssetProject")
        end = html.index("\nfunction assetRow", start)
        helper = html[start:end]
        script = r'''
const PROJECTS = [{id:"wealth"},{id:"ranked"},{id:"leo"}];
const state = {assets:[{id:"clip-1",project:"wealth"}]};
let saveAllowed = true;
function save(){return saveAllowed}
''' + helper + r'''
if (!setAssetProject("clip-1","ranked") || state.assets[0].project !== "ranked") process.exit(1);
if (setAssetProject("clip-1","unknown") || state.assets[0].project !== "ranked") process.exit(2);
if (setAssetProject("missing","leo")) process.exit(3);
saveAllowed = false;
if (setAssetProject("clip-1","leo") || state.assets[0].project !== "ranked") process.exit(4);
'''
        with tempfile.TemporaryDirectory() as folder:
            script_path = Path(folder) / "asset-project-test.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_asset_library_actions_use_safe_delegated_handlers(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-play-asset=', html)
        self.assertIn('data-remove-asset=', html)
        self.assertIn('document.addEventListener("click"', html)
        self.assertNotIn('onclick="playAsset(', html)
        self.assertNotIn('onclick="removeAsset(', html)

    def test_dashboard_javascript_passes_node_syntax_check(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.DOTALL)
        self.assertEqual(len(scripts), 1)
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "dashboard.js"
            script.write_text(scripts[0], encoding="utf-8")
            result = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


    def test_workspace_state_migrates_legacy_data_to_current_schema(self):
        html = (Path(__file__).resolve().parents[1] / "demo" / "index.html").read_text(encoding="utf-8")
        start = html.index("const WORKSPACE_SCHEMA_VERSION")
        end = html.index("\\nlet storedWorkspace", start)
        helpers = html[start:end]
        script = helpers + r'''
const legacy = loadWorkspaceState(JSON.stringify({assets:[{id:"old-media"}],notes:"keep",checks:{0:true},scenes:[{title:"Hook",time:"00:00"}]}));
if (legacy.schemaVersion !== 3) process.exit(1);
if (legacy.assets.length !== 1 || legacy.assets[0].id !== "old-media") process.exit(2);
if (legacy.notes !== "keep" || legacy.scenes[0].title !== "Hook") process.exit(3);
const current = loadWorkspaceState(JSON.stringify({schemaVersion:3,assets:[],notes:"current"}));
if (current.schemaVersion !== 3 || current.notes !== "current") process.exit(4);
const future = loadWorkspaceState(JSON.stringify({schemaVersion:99,assets:[{id:"future"}]}));
if (future.schemaVersion !== 3 || future.assets.length !== 0) process.exit(5);
'''
        with tempfile.TemporaryDirectory() as folder:
            script_path = Path(folder) / "workspace-migration-test.js"
            script_path.write_text(script, encoding="utf-8")
            result = subprocess.run(["node", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
