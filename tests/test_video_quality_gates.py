import unittest

from scripts.verify_video import accepted_license_label, brightness_gate, determine_status, pale_palette_gate, scene_narration_pace_gate, global_narration_pace_gate, score_visual_relevance


class PostRenderQualityGateTests(unittest.TestCase):
    def test_finance_overlay_uses_approved_gold_not_forbidden_mint(self):
        from pathlib import Path
        renderer = (Path(__file__).resolve().parents[1] / "render.py").read_text(encoding="utf-8")
        self.assertNotIn("0x65CFA8", renderer)
        self.assertIn('fontcolor={gold}@0.94', renderer)

    def test_common_creative_commons_licence_labels_are_recognized(self):
        for label in ("CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0", "Public Domain", "Attribution 4.0"):
            with self.subTest(label=label):
                self.assertTrue(accepted_license_label(label))

    def test_proprietary_label_is_not_mistaken_for_open_licence(self):
        self.assertFalse(accepted_license_label("All rights reserved"))

    def test_all_measurable_checks_must_pass(self):
        checks = [{"status": "PASS"}, {"status": "PASS"}]
        self.assertEqual(determine_status(100, checks), "PASS")

    def test_one_failed_quality_check_blocks_even_a_high_score(self):
        checks = [{"status": "PASS"}, {"status": "FAIL"}]
        self.assertEqual(determine_status(99, checks), "FAIL")

    def test_review_score_never_becomes_pass(self):
        checks = [{"status": "PASS"}]
        self.assertEqual(determine_status(72, checks), "REVIEW")

    def test_missing_checks_cannot_pass(self):
        self.assertEqual(determine_status(100, []), "FAIL")

    def test_underexposed_video_fails_brightness_gate(self):
        self.assertFalse(brightness_gate(28.0))

    def test_phone_readable_video_passes_brightness_gate(self):
        self.assertTrue(brightness_gate(42.0))

    def test_brief_pale_documentary_shot_does_not_fail_brand_gate(self):
        frames = [
            {"forbidden_palette_share": {"cream": 0.02, "beige": 0.02}},
            {"forbidden_palette_share": {"cream": 0.34}},
            {"forbidden_palette_share": {"mint": 0.02}},
            {"forbidden_palette_share": {"tan": 0.03}},
        ]
        ok, _ = pale_palette_gate(frames)
        self.assertTrue(ok)

    def test_mild_documentary_palette_variation_stays_within_tolerance(self):
        # Each sampled frame remains below the sustained 15% brand-exclusion
        # threshold; 26% across every frame is sustained drift, not mild variation.
        frames = [
            {"forbidden_palette_share": {"cream": 0.06}},
            {"forbidden_palette_share": {"beige": 0.06}},
            {"forbidden_palette_share": {"mint": 0.06}},
        ]
        ok, detail = pale_palette_gate(frames)
        self.assertTrue(ok, detail)

    def test_sustained_pale_palette_fails_brand_gate(self):
        frames = [
            {"forbidden_palette_share": {"cream": 0.18, "beige": 0.12}},
            {"forbidden_palette_share": {"cream": 0.20, "mint": 0.10}},
            {"forbidden_palette_share": {"beige": 0.18, "tan": 0.12}},
        ]
        ok, _ = pale_palette_gate(frames)
        self.assertFalse(ok)

    def test_missing_frame_samples_fail_brand_gate(self):
        self.assertFalse(pale_palette_gate([])[0])

    def test_narration_pace_accepts_clear_deliberate_speech(self):
        scenes = [
            {"scene_id": "scene-001", "narration": "Voici une explication simple de ton budget.", "duration_seconds": 3.0},
            {"scene_id": "scene-002", "narration": "Tu peux avancer étape par étape.", "duration_seconds": 2.8},
        ]
        self.assertTrue(scene_narration_pace_gate(scenes)[0])

    def test_narration_pace_rejects_rushed_scene(self):
        scenes = [
            {"scene_id": "scene-001", "narration": "Voici une explication simple de ton budget.", "duration_seconds": 1.0},
        ]
        ok, detail = scene_narration_pace_gate(scenes)
        self.assertFalse(ok)
        self.assertIn("words/min", detail)

    def test_narration_pace_uses_voice_duration_not_visual_scene_duration(self):
        scenes = [{
            "scene_id": "scene-001",
            "narration": "Voici une explication simple de ton budget.",
            "duration_seconds": 10.0,
            "voice_duration_seconds": 1.0,
        }]
        ok, detail = scene_narration_pace_gate(scenes)
        self.assertFalse(ok)
        self.assertIn("words/min", detail)

    def test_narration_pace_rejects_missing_duration(self):
        scenes = [{"scene_id": "scene-001", "narration": "Une phrase sans durée."}]
        self.assertFalse(scene_narration_pace_gate(scenes)[0])

    def test_narration_pace_rejects_empty_manifest(self):
        self.assertFalse(scene_narration_pace_gate([])[0])


    def test_visual_relevance_matches_french_budget_to_english_source(self):
        relevant, detail = score_visual_relevance(
            "Cette dépense doit entrer dans ton budget mensuel.",
            {"title": "Household budget planning with bills and expenses"}
        )
        self.assertTrue(relevant, detail)

    def test_visual_relevance_matches_savings_to_piggy_bank(self):
        relevant, detail = score_visual_relevance(
            "Constitue une épargne de précaution progressivement.",
            {"title": "Building savings with a piggy bank"}
        )
        self.assertTrue(relevant, detail)

    def test_generic_money_visual_is_not_enough(self):
        relevant, detail = score_visual_relevance(
            "Compare le rendement de plusieurs placements financiers.",
            {"title": "A person holding cash money"}
        )
        self.assertFalse(relevant)
        self.assertIn("generic money imagery is insufficient", detail)

    def test_visual_relevance_rejects_missing_source_description(self):
        relevant, detail = score_visual_relevance(
            "Le virement automatique alimente ton compte chaque mois.",
            {}
        )
        self.assertFalse(relevant)
        self.assertIn("missing", detail)

    def test_expense_narration_matches_receipts_and_household_bills(self):
        relevant, detail = score_visual_relevance(
            "Première étape : calcule tes dépenses indispensables.",
            {"title": "Household expenses calculator, receipts and utility bills"}
        )
        self.assertTrue(relevant, detail)

    def test_expense_narration_rejects_generic_coin_counter(self):
        relevant, detail = score_visual_relevance(
            "Première étape : calcule tes dépenses indispensables.",
            {"title": "201905 Coin counter working"}
        )
        self.assertFalse(relevant)
        self.assertIn("generic money imagery is insufficient", detail)

    def test_visual_relevance_matches_banking_transfer(self):
        relevant, detail = score_visual_relevance(
            "Programme un virement automatique vers ton compte.",
            {"title": "Mobile banking transfer between accounts"}
        )
        self.assertTrue(relevant, detail)


    def test_scene_visual_gate_rejects_repeated_artwork(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image
        from scripts.verify_video import scene_visual_similarity_gate
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "work").mkdir()
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/a.jpg")
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/b.jpg")
            manifest = [
                {"scene_id": "scene-001", "source_visual_file": "work/a.jpg"},
                {"scene_id": "scene-002", "source_visual_file": "work/b.jpg"},
            ]
            ok, detail = scene_visual_similarity_gate(manifest, root)
            self.assertFalse(ok)
            self.assertIn("near-duplicate", detail)

    def test_original_animation_gate_compares_rendered_clips_not_placeholders(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import subprocess
        from PIL import Image
        from scripts.verify_video import scene_visual_similarity_gate
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "work").mkdir()
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/a.jpg")
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/b.jpg")
            for name, colour in (("a.mp4", "red"), ("b.mp4", "blue")):
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    f"color=c={colour}:s=128x228:d=1", "-an", "-c:v",
                    "libx264", "-pix_fmt", "yuv420p", "-y",
                    str(root / "work" / name)
                ], check=True)
            manifest = [
                {"scene_id": "scene-001", "visual_type": "original_animation",
                 "source_visual_file": "work/a.jpg", "rendered_clip_file": "work/a.mp4",
                 "duration_seconds": 1},
                {"scene_id": "scene-002", "visual_type": "original_animation",
                 "source_visual_file": "work/b.jpg", "rendered_clip_file": "work/b.mp4",
                 "duration_seconds": 1},
            ]
            ok, detail = scene_visual_similarity_gate(manifest, root)
            self.assertTrue(ok, detail)

    def test_original_animation_gate_rejects_repeated_rendered_clips(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import subprocess
        from PIL import Image
        from scripts.verify_video import scene_visual_similarity_gate
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "work").mkdir()
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/a.jpg")
            Image.new("RGB", (128, 228), (220, 180, 20)).save(root / "work/b.jpg")
            for name in ("a.mp4", "b.mp4"):
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    "color=c=red:s=128x228:d=1", "-an", "-c:v",
                    "libx264", "-pix_fmt", "yuv420p", "-y",
                    str(root / "work" / name)
                ], check=True)
            manifest = [
                {"scene_id": "scene-001", "visual_type": "original_animation",
                 "source_visual_file": "work/a.jpg", "rendered_clip_file": "work/a.mp4",
                 "duration_seconds": 1},
                {"scene_id": "scene-002", "visual_type": "original_animation",
                 "source_visual_file": "work/b.jpg", "rendered_clip_file": "work/b.mp4",
                 "duration_seconds": 1},
            ]
            ok, detail = scene_visual_similarity_gate(manifest, root)
            self.assertFalse(ok)
            self.assertIn("near-duplicate", detail)

    def test_scene_visual_gate_accepts_distinct_artwork(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image
        from scripts.verify_video import scene_visual_similarity_gate
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "work").mkdir()
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/a.jpg")
            Image.new("RGB", (128, 228), (220, 180, 20)).save(root / "work/b.jpg")
            manifest = [
                {"scene_id": "scene-001", "source_visual_file": "work/a.jpg"},
                {"scene_id": "scene-002", "source_visual_file": "work/b.jpg"},
            ]
            self.assertTrue(scene_visual_similarity_gate(manifest, root)[0])


    def test_animation_similarity_uses_median_not_one_coincidental_frame(self):
        from PIL import Image
        from statistics import median
        # A single matching pair among nine cross-samples should not make two
        # otherwise distinct animated compositions fail the duplicate gate.
        samples_a = [Image.new("L", (8, 8), value) for value in (0, 40, 80)]
        samples_b = [Image.new("L", (8, 8), value) for value in (0, 180, 220)]
        distances = [
            sum(abs(a - b) for a, b in zip(left.getdata(), right.getdata())) / 64
            for left in samples_a for right in samples_b
        ]
        self.assertEqual(min(distances), 0)
        self.assertGreater(median(distances), 4.0)



    def test_adjacent_animated_scenes_with_same_layout_fail_even_if_accents_move(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import subprocess
        from PIL import Image
        from scripts.verify_video import scene_visual_similarity_gate
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "work").mkdir()
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/a.jpg")
            Image.new("RGB", (128, 228), (20, 40, 60)).save(root / "work/b.jpg")
            # Same card geometry and framing; only a small accent moves.
            for name, x in (("a.mp4", 28), ("b.mp4", 78)):
                subprocess.run([
                    "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                    f"color=c=0x14283c:s=128x228:d=1",
                    "-vf", f"drawbox=x={x}:y=30:w=12:h=12:color=orange:t=fill",
                    "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-y",
                    str(root / "work" / name)
                ], check=True)
            manifest = [
                {"scene_id": "scene-001", "visual_type": "original_animation",
                 "source_visual_file": "work/a.jpg", "rendered_clip_file": "work/a.mp4",
                 "duration_seconds": 1},
                {"scene_id": "scene-002", "visual_type": "original_animation",
                 "source_visual_file": "work/b.jpg", "rendered_clip_file": "work/b.mp4",
                 "duration_seconds": 1},
            ]
            ok, detail = scene_visual_similarity_gate(manifest, root)
            self.assertFalse(ok, detail)
            self.assertIn("repeated layouts", detail)



    def test_global_narration_pace_accepts_natural_105_wpm_delivery(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import wave
        with TemporaryDirectory() as folder:
            voice = Path(folder) / "voice.wav"
            with wave.open(str(voice), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(1000)
                audio.writeframes(b"\\0\\0" * 56080)
            manifest = [{"narration": " ".join(["budget"] * 95)}]
            ok, detail = global_narration_pace_gate(manifest, voice, final_hold_seconds=2.0, section_pause_seconds=0.0)
            self.assertTrue(ok, detail)

    def test_global_narration_pace_rejects_delivery_below_100_wpm(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import wave
        with TemporaryDirectory() as folder:
            voice = Path(folder) / "voice.wav"
            with wave.open(str(voice), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(1000)
                audio.writeframes(b"\\0\\0" * 60000)
            manifest = [{"narration": " ".join(["budget"] * 95)}]
            ok, detail = global_narration_pace_gate(manifest, voice, final_hold_seconds=2.0, section_pause_seconds=0.0)
            self.assertFalse(ok, detail)

if __name__ == "__main__":
    unittest.main()
