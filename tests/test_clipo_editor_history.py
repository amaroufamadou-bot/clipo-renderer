import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class ClipoEditorHistoryTests(unittest.TestCase):
    def test_storyboard_has_explicit_undo_and_redo_controls(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="undoScenes"', source)
        self.assertIn('id="redoScenes"', source)
        self.assertIn('title="Annuler la dernière modification"', source)
        self.assertIn('title="Rétablir la modification"', source)

    def test_history_is_per_video_bounded_and_clears_redo_after_new_change(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            "editorHistoryVideoId",
            "editorUndoStack=[]",
            "editorRedoStack=[]",
            "editorHistoryVideoId!==video.id",
            "if(editorUndoStack.length>50)editorUndoStack.shift()",
            "editorRedoStack=[]",
            "if(target.length>50)target.shift()",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)

    def test_structural_and_saved_scene_edits_are_recorded(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('commitEditorChange(v);v.scenes.push({text:"Nouvelle scène"', source)
        self.assertIn('commitEditorChange(v);document.querySelectorAll("[data-scene]")', source)
        self.assertIn('if(remove!==undefined&&v.scenes.length===1)', source)
        self.assertIn('else if(duplicate!==undefined)', source)

    def test_undo_redo_restores_scene_snapshots_and_persists(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('video.scenes=JSON.parse(source.pop());save();renderStudio()', source)
        self.assertIn('applyEditorHistory("undo")', source)
        self.assertIn('applyEditorHistory("redo")', source)

    def test_keyboard_shortcuts_do_not_intercept_text_fields(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('event.key.toLowerCase()==="z"', source)
        self.assertIn('event.key.toLowerCase()==="y"', source)
        self.assertIn('target.tagName)||target.isContentEditable', source)


if __name__ == "__main__":
    unittest.main()


class ClipoMediaRightsTests(unittest.TestCase):
    def test_library_exposes_rights_and_attribution_metadata(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            "data-rights-status",
            "data-rights-source",
            "data-rights-attribution",
            "data-save-rights",
            "Licence vérifiée",
            "Domaine public vérifié",
            "Autorisation obtenue",
            "Usage restreint",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)

    def test_rights_metadata_is_saved_to_workspace_and_requires_https_source(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('if(u.protocol!=="https:")throw Error()', source)
        self.assertIn('cloudClient.from("assets").update({metadata}).eq("id",saveKey)', source)
        self.assertIn('asset.metadata=metadata;save()', source)
        self.assertIn('rights:{status,sourceUrl,attribution,updatedAt:new Date().toISOString()}', source)

    def test_workspace_asset_hydration_preserves_rights_metadata(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("metadata:a.metadata||{}", source)
