import tempfile
import unittest
from pathlib import Path

from scripts.scene_editor import ALLOWED_AUDIO_PREVIEWS, ass_from_srt, edit_subtitle_caption, move_scene_before, parse_multipart, render_page, reorder_manifest, reorder_srt, subtitles_by_scene
from scripts.regenerate_scene import validate_audio_mix


class SceneEditorTests(unittest.TestCase):
    def test_audio_preview_formats_are_allowlisted(self):
        for extension in (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac"):
            self.assertIn(extension, ALLOWED_AUDIO_PREVIEWS)

    def test_audio_mix_validation_accepts_supported_ranges(self):
        self.assertEqual(validate_audio_mix(0.055, 1.0), (0.055, 1.0))
        self.assertEqual(validate_audio_mix(0.0, 0.5), (0.0, 0.5))
        self.assertEqual(validate_audio_mix(0.12, 1.5), (0.12, 1.5))

    def test_audio_mix_validation_rejects_out_of_range_and_boolean_values(self):
        for music, voice in ((-0.001, 1.0), (0.121, 1.0), (0.05, 0.49),
                             (0.05, 1.51), (True, 1.0), (0.05, False)):
            with self.subTest(music=music, voice=voice), self.assertRaises(ValueError):
                validate_audio_mix(music, voice)

    def make_episode(self, folder):
        (folder / "subtitles.srt").write_text(
            "1\n00:00:00,000 --> 00:00:01,000\nBonjour\n", encoding="utf-8"
        )
        (folder / "subtitles.ass").write_text("[Script Info]\n", encoding="utf-8")
        work = folder / "work"
        work.mkdir()
        for name in ("visual.jpg", "voice.wav", "clip.mp4"):
            (work / name).write_bytes(b"asset")
        metadata = {
            "title": "<script>alert(1)</script>",
            "scenes": 1,
            "scene_manifest": [{
                "scene_id": "scene-001",
                "scene": 1,
                "role": "EXPLICATION",
                "narration": "Construire son filet de sécurité.",
                "duration_seconds": 1.0,
                "source_visual_file": "work/visual.jpg",
                "voice_file": "work/voice.wav",
                "rendered_clip_file": "work/clip.mp4",
            }],
        }
        import json
        (folder / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")

    def test_editor_page_lists_scenes_and_escapes_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.make_episode(folder)
            (folder / "clipo-video.mp4").write_bytes(b"video")
            page = render_page(folder)
            self.assertIn("scene-001", page)
            self.assertIn("Construire son filet de sécurité.", page)
            self.assertIn("&lt;script&gt;", page)
            self.assertNotIn("<script>alert(1)</script>", page)
            self.assertIn("/regenerate", page)
            self.assertIn("/reorder", page)
            self.assertIn("Timeline · 1 scènes", page)
            self.assertIn("data-seek=", page)
            self.assertIn("timeline-track", page)
            self.assertIn("id=\"editor-video\"", page)
            self.assertIn("Voir dans le montage", page)
            self.assertIn("NARRATION · 1.00 s", page)
            self.assertIn("SOUS-TITRES", page)
            self.assertIn("Bonjour", page)
            self.assertIn("<audio controls", page)
            self.assertIn("data-play-scene=", page)
            self.assertIn("Écouter la scène synchronisée", page)
            self.assertIn('action="/audio"', page)
            self.assertIn('id="music-gain"', page)
            self.assertIn('id="voice-gain"', page)
            self.assertIn("Appliquer le mixage et relancer la QA", page)
            self.assertIn('name="music"', page)
            self.assertIn("Importer / remplacer la musique", page)
            self.assertIn("Enregistrer le sous-titre", page)
            self.assertIn('draggable="true"', page)
            self.assertIn("dragstart", page)
            self.assertIn('action="/subtitles"', page)
            self.assertIn("Monter", page)
            self.assertIn("Descendre", page)
            self.assertIn('action="/undo"', page)
            self.assertIn('action="/redo"', page)
            self.assertIn("Annuler", page)
            self.assertIn("Rétablir", page)
            self.assertIn("/export", page)
            self.assertIn("Préparer les exports multiplateformes", page)
            self.assertIn("Générer les 7 packs de livraison", page)
            self.assertIn("CLIPO Studio", page)
            self.assertIn('class="sidebar"', page)
            self.assertIn('class="metrics"', page)
            self.assertIn('class="hero"', page)
            self.assertIn('id="exports"', page)
            self.assertIn("Rien n'est envoyé ni publié.", page)

    def test_timeline_reorders_scenes_without_mutating_original(self):
        scenes = [{"scene_id": f"scene-{i:03d}", "duration_seconds": float(i)} for i in range(1, 4)]
        reordered = reorder_manifest(scenes, "scene-003", "up")
        self.assertEqual([x["scene_id"] for x in reordered], ["scene-001", "scene-003", "scene-002"])
        self.assertEqual([x["scene_id"] for x in scenes], ["scene-001", "scene-002", "scene-003"])

    def test_timeline_rejects_unknown_scene_and_invalid_direction(self):
        scenes = [{"scene_id": "scene-001"}]
        with self.assertRaises(ValueError):
            reorder_manifest(scenes, "missing", "up")
        with self.assertRaises(ValueError):
            reorder_manifest(scenes, "scene-001", "left")
        with self.assertRaises(ValueError):
            reorder_manifest(scenes, "scene-001", "up")

    def test_srt_blocks_follow_scene_reordering_and_keep_sync(self):
        manifest = [
            {"scene_id": "a", "duration_seconds": 2.0},
            {"scene_id": "b", "duration_seconds": 2.0},
        ]
        raw = "1\n00:00:00,000 --> 00:00:01,000\nPremier\n\n2\n00:00:02,100 --> 00:00:03,100\nSecond\n"
        ordered = [manifest[1], manifest[0]]
        result = reorder_srt(raw, manifest, ordered)
        self.assertIn("00:00:00,100 --> 00:00:01,100\nSecond", result)
        self.assertIn("00:00:02,000 --> 00:00:03,000\nPremier", result)

    def test_subtitle_caption_edit_preserves_timecode_and_number(self):
        raw = "1\n00:00:00,000 --> 00:00:01,000\nBonjour\n"
        edited = edit_subtitle_caption(raw, 1, "Bonjour à tous")
        self.assertIn("1\n00:00:00,000 --> 00:00:01,000\nBonjour à tous", edited)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.00,Default", ass_from_srt(edited))
        self.assertIn("Bonjour à tous", ass_from_srt(edited))

    def test_subtitle_caption_edit_rejects_invalid_input(self):
        raw = "1\n00:00:00,000 --> 00:00:01,000\nBonjour\n"
        for cue, text in ((2, "Absent"), (1, ""), (1, "x" * 181), (1, "a\nb\nc\nd")):
            with self.subTest(cue=cue, text=text), self.assertRaises(ValueError):
                edit_subtitle_caption(raw, cue, text)

    def test_subtitle_caption_edit_rejects_duplicate_cue_ids(self):
        raw = "1\n00:00:00,000 --> 00:00:01,000\nA\n\n1\n00:00:01,000 --> 00:00:02,000\nB\n"
        with self.assertRaises(ValueError):
            edit_subtitle_caption(raw, 1, "C")

    def test_drag_drop_moves_scene_before_or_after_target(self):
        manifest = [{"scene_id": name} for name in ("A", "B", "C")]
        self.assertEqual([x["scene_id"] for x in move_scene_before(manifest, "C", "A", "before")], ["C", "A", "B"])
        self.assertEqual([x["scene_id"] for x in move_scene_before(manifest, "A", "B", "after")], ["B", "A", "C"])

    def test_drag_drop_rejects_unknown_ids_and_invalid_placement(self):
        manifest = [{"scene_id": "A"}, {"scene_id": "B"}]
        for source, target, placement in (("X", "A", "before"), ("A", "X", "before"), ("A", "B", "side")):
            with self.subTest(source=source, target=target, placement=placement), self.assertRaises(ValueError):
                move_scene_before(manifest, source, target, placement)

    def test_subtitle_track_is_grouped_by_scene_with_timecodes(self):
        manifest = [
            {"scene_id": "a", "duration_seconds": 2.0},
            {"scene_id": "b", "duration_seconds": 2.0},
        ]
        raw = "1\n00:00:00,200 --> 00:00:01,000\nIntroduction\n\n2\n00:00:02,100 --> 00:00:03,000\nConclusion\n"
        tracks = subtitles_by_scene(raw, manifest)
        self.assertEqual(tracks["a"][0][0], 1)
        self.assertEqual(tracks["a"][0][2], "Introduction")
        self.assertEqual(tracks["b"][0][0], 2)
        self.assertEqual(tracks["b"][0][2], "Conclusion")
        self.assertIn("00:00:02,100", tracks["b"][0][1])

    def test_subtitle_track_preserves_global_cue_numbers_across_scenes(self):
        manifest = [
            {"scene_id": "a", "duration_seconds": 2.0},
            {"scene_id": "b", "duration_seconds": 2.0},
            {"scene_id": "c", "duration_seconds": 2.0},
        ]
        raw = (
            "1\\n00:00:00,200 --> 00:00:01,000\\nUn\\n\\n"
            "2\\n00:00:02,100 --> 00:00:03,000\\nDeux\\n\\n"
            "3\\n00:00:04,100 --> 00:00:05,000\\nTrois\\n"
        )
        tracks = subtitles_by_scene(raw, manifest)
        self.assertEqual([tracks[key][0][0] for key in ("a", "b", "c")], [1, 2, 3])
        self.assertEqual([tracks[key][0][2] for key in ("a", "b", "c")], ["Un", "Deux", "Trois"])

    def test_subtitle_track_rejects_cross_scene_caption(self):
        manifest = [{"scene_id": "a", "duration_seconds": 2.0}, {"scene_id": "b", "duration_seconds": 2.0}]
        raw = "1\n00:00:01,500 --> 00:00:02,500\nCoupe\n"
        with self.assertRaises(ValueError):
            subtitles_by_scene(raw, manifest)

    def test_srt_reorder_rejects_cross_scene_caption(self):
        manifest = [
            {"scene_id": "a", "duration_seconds": 2.0},
            {"scene_id": "b", "duration_seconds": 2.0},
        ]
        raw = "1\n00:00:01,500 --> 00:00:02,500\nCoupe\n"
        with self.assertRaises(ValueError):
            reorder_srt(raw, manifest, list(reversed(manifest)))

    def test_multipart_parser_reads_fields_and_image(self):
        boundary = "scene-editor-boundary"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="scene_id"\r\n\r\n'
            "scene-001\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="mode"\r\n\r\n'
            "visual\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="visual"; filename="replacement.png"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode("ascii") + b"PNGDATA" + f"\r\n--{boundary}--\r\n".encode("ascii")
        fields, upload = parse_multipart(f"multipart/form-data; boundary={boundary}", body)
        self.assertEqual(fields, {"scene_id": "scene-001", "mode": "visual"})
        self.assertEqual(upload, ("replacement.png", b"PNGDATA"))

    def test_multipart_parser_accepts_music_upload_field(self):
        boundary = "music-editor-boundary"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="music"; filename="background.mp3"\r\n'
            "Content-Type: audio/mpeg\r\n\r\n"
        ).encode("ascii") + b"MP3DATA" + f"\r\n--{boundary}--\r\n".encode("ascii")
        fields, upload = parse_multipart(f"multipart/form-data; boundary={boundary}", body)
        self.assertEqual(fields, {})
        self.assertEqual(upload, ("background.mp3", b"MP3DATA"))

    def test_multipart_parser_rejects_non_multipart(self):
        with self.assertRaises(ValueError):
            parse_multipart("application/json", b"{}")

    def test_multipart_parser_enforces_upload_limit(self):
        with self.assertRaises(ValueError):
            parse_multipart("multipart/form-data; boundary=x", b"x" * (20 * 1024 * 1024 + 1))


if __name__ == "__main__":
    unittest.main()
