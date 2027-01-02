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

class ClipoTimelineOverviewTests(unittest.TestCase):
    def test_timeline_has_four_named_tracks_and_duration_scale(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            "function renderTimeline(v)",
            'lane("VIDÉO",visual)',
            'lane("VOIX",voice)',
            'lane("MUSIQUE",musicLane)',
            'lane("SOUS-TITRES",subtitleLane)',
            "durations.reduce((a,b)=>a+b,0)",
            "data-timeline-scene",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)

    def test_timeline_clips_open_the_corresponding_scene_editor(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('root.innerHTML=renderTimeline(v)+v.scenes.map', source)
        self.assertIn('const clip=e.target.closest("[data-timeline-scene]")', source)
        self.assertIn("const index=clip.dataset.timelineScene", source)
        self.assertIn('document.querySelector(\'[data-scene="\'+index+\'"]\')', source)

    def test_timeline_discloses_features_that_are_not_yet_editable(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("Les cues SRT sont positionnés sur la piste selon leurs timecodes.", source)
        self.assertIn("Le déplacement indépendant des clips, la synchronisation audio et la prévisualisation vidéo restent à développer. Le découpage de scène au repère est disponible.", source)

    def test_timeline_supports_drag_and_drop_reordering_with_history(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('draggable="true" class="btn small" data-timeline-scene=', source)
        self.assertIn('addEventListener("dragstart"', source)
        self.assertIn('addEventListener("dragover"', source)
        self.assertIn('addEventListener("drop"', source)
        self.assertIn('commitEditorChange(v);const moved=v.scenes.splice(from,1)[0];v.scenes.splice(to,0,moved);renderStudio()', source)

    def test_timeline_has_interactive_playhead_and_active_scene_feedback(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        for marker in (
            'id="timelinePlayhead"',
            'id="timelinePlayheadLabel"',
            "timelinePlayheadByVideo",
            'e.target.id!=="timelinePlayhead"',
            'Scène "+(active+1)+"/"+durations.length',
            "node.style.outline=Number(node.dataset.timelineScene)===active",
            "ne constitue pas encore une prévisualisation vidéo synchronisée",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)


    def test_scene_duration_changes_update_timeline_and_persist_with_undo_history(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('addEventListener("change",e=>{const field=e.target.closest("[data-duration]")', source)
        self.assertIn('commitEditorChange(v);document.querySelectorAll("[data-scene]").forEach(node=>v.scenes[Number(node.dataset.scene)].text=node.value);', source)
        self.assertIn('v.scenes[index].duration=duration;field.value=duration;save();const timeline=document.getElementById("sceneList").firstElementChild;if(timeline)timeline.outerHTML=renderTimeline(v)', source)


    def test_timeline_can_split_a_scene_at_playhead_and_record_history(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("data-split=\"'+i+'\"", source)
        self.assertIn("function timelineSceneRange(v,index)", source)
        self.assertIn("function timelineSceneCanSplit(v,index)", source)
        self.assertIn('node.disabled=!timelineSceneCanSplit(v,Number(node.dataset.split))', source)
        self.assertIn("v.scenes.splice(index,1,{...original,text:words.slice(0,firstCount).join", source)
        self.assertIn("transition:\"cut\"", source)


    def test_duration_autosave_preserves_unsaved_scene_text_visuals_and_transitions(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        marker = 'commitEditorChange(v);document.querySelectorAll("[data-scene]").forEach(node=>v.scenes[Number(node.dataset.scene)].text=node.value);'
        self.assertIn(marker, source)
        self.assertIn('document.querySelectorAll("[data-visual]").forEach(node=>v.scenes[Number(node.dataset.visual)].visualPrompt=node.value.trim())', source)
        self.assertIn('document.querySelectorAll("[data-transition]").forEach(node=>v.scenes[Number(node.dataset.transition)].transition=node.value)', source)


    def test_scene_duration_input_supports_tenth_second_precision(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('type="number" min="1" max="180" step="0.1" data-duration=', source)

    def test_subtitle_editor_parses_validates_edits_and_serializes_cues(self):
        source = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("function parseSubtitleCues(raw)", source)
        self.assertIn("function serializeSubtitleCues(cues)", source)
        self.assertIn('data-cue-start=', source)
        self.assertIn('data-cue-end=', source)
        self.assertIn('data-cue-text=', source)
        self.assertIn('e.target.id==="addSubtitleCue"', source)
        self.assertIn("WEBVTT", source)
        self.assertIn("function parseSubtitleTime(value)", source)
        self.assertIn('class="timeline-subtitle-cue"', source)
        self.assertIn('draggable="true" role="button" tabindex="0" data-cue-index=', source)
        self.assertIn('e.target.closest("[data-subtitle-track]")', source)
        self.assertIn("timelineCueDragIndex", source)
        self.assertIn("function refreshTimelinePreview()", source)



if __name__ == "__main__":
    unittest.main()
