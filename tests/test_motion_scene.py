import unittest
import inspect
import array
import tempfile
import wave
from pathlib import Path

from motion_scene import semantic, specific_visual_kind, select_student_pose, _speech_activity, fit_headline_lines, finance_scene_values, finance_summary_metric


class SemanticSceneTests(unittest.TestCase):
    def test_headlines_wrap_without_truncating_the_spoken_beat(self):
        class FakeDraw:
            def textbbox(self, xy, value, font):
                return (0, 0, len(value) * 13, 30)
        lines, size = fit_headline_lines(FakeDraw(), "SECOND IDENTIFY ONE EXPENSIVE CUSTOMER PROBLEM TODAY")
        self.assertLessEqual(len(lines), 3)
        self.assertEqual(" ".join(lines.split() if isinstance(lines, str) else lines),
                         "SECOND IDENTIFY ONE EXPENSIVE CUSTOMER PROBLEM TODAY")
        self.assertGreaterEqual(size, 18)

    def test_renderer_does_not_destroy_native_scene_resolution(self):
        from motion_scene import render_motion_scene
        source = inspect.getsource(render_motion_scene)
        self.assertNotIn("resize((270,480)", source)
        self.assertNotIn("quantize(colors=64", source)
        self.assertIn("proc.stdin.write(im.tobytes())", source)

    def test_local_business_topics_use_business_scenes(self):
        for phrase in (
            "Trouver son premier client",
            "Une boutique sans site internet",
            "Préparer une maquette pour un commerce local",
            "Envoyer un devis à un artisan",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(semantic(phrase), "business")

    def test_finance_beats_override_generic_business_scenes(self):
        for phrase in (
            "A shop sells one hundred products. Revenue is two thousand dollars.",
            "Costs include materials, shipping, wages and rent.",
            "That leaves three hundred dollars before tax. This is profit.",
            "Customers may pay late, leaving the business short of money today.",
            "Track all three. Revenue measures sales. Profit measures performance.",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(specific_visual_kind(phrase, "business finance explainer"), "finance")

    def test_finance_visuals_use_only_figures_explicitly_spoken_in_context(self):
        values = finance_scene_values("A shop sells one hundred products for twenty dollars each. Revenue is two thousand dollars. Costs are eight hundred for materials, three hundred for shipping, four hundred in wages and two hundred in rent. That leaves three hundred dollars. Total costs are one thousand seven hundred dollars.")
        self.assertEqual(values["units"], 100)
        self.assertEqual(values["unit_price"], 20)
        self.assertEqual(values["revenue"], 2000)
        self.assertEqual(values["materials"], 800)
        self.assertEqual(values["shipping"], 300)
        self.assertEqual(values["wages"], 400)
        self.assertEqual(values["rent"], 200)
        self.assertEqual(values["total_costs"], 1700)
        self.assertIsNone(finance_scene_values("Revenue is growing.")["revenue"])

    def test_finance_values_derive_totals_and_profit_without_hardcoded_figures(self):
        from motion_scene import validate_finance_context
        values = validate_finance_context(
            "A shop sells one hundred products for twenty dollars each. "
            "Revenue is two thousand dollars. Costs include eight hundred for materials, "
            "three hundred for shipping, four hundred in wages and two hundred in rent. "
            "Total costs are one thousand seven hundred dollars."
        )
        self.assertEqual(values["revenue"], 2000)
        self.assertEqual(values["total_costs"], 1700)
        self.assertEqual(values["profit"], 300)

    def test_finance_values_accept_digit_based_scripts(self):
        from motion_scene import finance_scene_values
        values = finance_scene_values(
            "A shop sells 100 products for $20 each. Revenue $2,000. "
            "Materials $800, shipping $300, wages $400, rent $200. Total costs $1,700."
        )
        self.assertEqual(values["units"], 100)
        self.assertEqual(values["unit_price"], 20)
        self.assertEqual(values["revenue"], 2000)
        self.assertEqual(values["materials"], 800)
        self.assertEqual(values["shipping"], 300)
        self.assertEqual(values["wages"], 400)
        self.assertEqual(values["rent"], 200)
        self.assertEqual(values["total_costs"], 1700)
        self.assertEqual(values["profit"], 300)

    def test_cash_flow_summary_never_reuses_profit_as_a_cash_amount(self):
        values = {"revenue": 2000, "profit": 300}
        self.assertEqual(finance_summary_metric(0, values), "$2,000")
        self.assertEqual(finance_summary_metric(1, values), "$300")
        self.assertEqual(finance_summary_metric(2, values), "WHEN PAID")
        self.assertNotEqual(finance_summary_metric(2, values), finance_summary_metric(1, values))

    def test_mobile_finance_labels_are_larger_and_hook_has_a_short_motion_reveal(self):
        from motion_scene import draw_finance_scene, render_motion_scene
        finance = inspect.getsource(draw_finance_scene)
        hook = inspect.getsource(render_motion_scene)
        self.assertIn('reveal_progress=max(0.0,min(1.0,(t-reveal_start)/.32))', finance)
        self.assertIn('text(d,label,(x+10,345+reveal_offset),20,col)', finance)
        self.assertIn('text(d,sub,(x+10,410+reveal_offset),20,ink)', finance)
        self.assertIn('text(d,metric,(x+10,462+reveal_offset),20 if i==2 else 23,ink)', finance)
        self.assertIn('text(d,"TODAY",(350,385),35,ink)', finance)
        self.assertIn('amount_progress=max(0.0,min(1.0,(t-(.28+i*.27))/.30))', finance)
        self.assertIn('intro_progress=min(1.0,max(0.0,t/0.55))', hook)
        self.assertIn('intro_offset=int((1.0-intro_ease)*24)', hook)

    def test_cash_flow_scene_compares_late_customer_receipts_with_expenses_due_today(self):
        from motion_scene import draw_finance_scene
        source = inspect.getsource(draw_finance_scene)
        self.assertIn('text(d,"CUSTOMER PAYS"', source)
        self.assertIn('text(d,"LATER"', source)
        self.assertIn('text(d,"EXPENSES DUE"', source)
        self.assertIn('text(d,"TODAY"', source)
        self.assertIn('text(d,"CASH OUTFLOW"', source)
        self.assertNotIn('text(d,"CASH AVAILABLE"', source)

    def test_profit_equation_is_not_delayed_or_hidden_during_its_scene(self):
        from motion_scene import draw_finance_scene
        source = inspect.getsource(draw_finance_scene)
        self.assertNotIn("if t > 1.25", source)
        self.assertIn('equation=f"{money(values[\'revenue\'])} - {money(values[\'total_costs\'])} = {money(values[\'profit\'])}"', source)

    def test_incomplete_itemized_finance_example_is_blocked(self):
        from motion_scene import validate_finance_context
        with self.assertRaisesRegex(ValueError, "Finance visual QA blocked"):
            validate_finance_context("Costs include materials, shipping, wages and rent.")

    def test_generic_business_proposal_is_not_misclassified_as_finance(self):
        self.assertEqual(specific_visual_kind("Send a proposal to a local shop"), "client")

    def test_finance_classifier_covers_revenue_costs_profit_and_cash_timing(self):
        cases = {
            "Revenue grows when the shop sells more products": "finance",
            "Materials, shipping, wages and rent are business costs": "finance",
            "Profit is what remains before tax": "finance",
            "The customer paid late, so cash flow is tight today": "finance",
        }
        for phrase, expected in cases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(specific_visual_kind(phrase), expected)

    def test_client_outreach_beats_generic_non_financial_wording(self):
        cases = (
            "Find one local shop with an outdated website",
            "Send a proposal to a local shop",
            "Write a personalized message to a potential customer",
            "Follow up with the owner after the meeting",
        )
        for phrase in cases:
            with self.subTest(phrase=phrase):
                self.assertEqual(specific_visual_kind(phrase), "client")

    def test_financial_context_does_not_change_client_outreach_without_financial_beat(self):
        self.assertEqual(
            specific_visual_kind("Send a proposal to a local shop", "business finance explainer"),
            "client",
        )

    def test_student_first_client_visuals_are_topic_specific(self):
        self.assertEqual(specific_visual_kind("If you are a student with almost no money"), "student")
        self.assertEqual(specific_visual_kind("Start with a skill you can already use"), "skill")
        self.assertEqual(specific_visual_kind("Write a short personal message to a potential customer"), "client")
        self.assertEqual(specific_visual_kind("Record the sale, costs and profit from your first payment"), "finance")

    def test_mascot_pose_tracks_the_spoken_beat_without_new_designs(self):
        self.assertEqual(select_student_pose("HOOK", "You need one useful sample", 0), "pointing")
        self.assertEqual(select_student_pose("EXPLICATION", "Here is one example", 1), "presenting")
        self.assertEqual(select_student_pose("CALL TO ACTION", "Take the next step", 2), "presenting")
        self.assertEqual(select_student_pose("EXPLICATION", "The process starts today", 3), "standing")

    def test_existing_topics_keep_their_scene_families(self):
        self.assertEqual(semantic("La hausse des prix"), "shopping")
        self.assertEqual(semantic("Les taux de crédit"), "bank")
        self.assertEqual(semantic("Le risque de perte"), "risk")

    def test_compound_interest_context_overrides_ambiguous_words(self):
        self.assertEqual(
            semantic(
                "Et si ton argent pouvait travailler pendant que tu dors ?",
                "Les intérêts composés font grandir une épargne et les intérêts gagnés produisent des intérêts.",
            ),
            "growth",
        )
        self.assertEqual(
            semantic(
                "Les intérêts gagnés produisent d'autres gains.",
                "Les intérêts composés et le capital réinvesti.",
            ),
            "growth",
        )

    def test_mouth_activity_tracks_silence_and_spoken_audio(self):
        sample_rate = 22050
        samples = array.array("h", [0] * (sample_rate // 2))
        samples.extend(5000 if i % 2 else -5000 for i in range(sample_rate // 2))
        with tempfile.TemporaryDirectory() as folder:
            audio_path = Path(folder) / "voice.wav"
            with wave.open(str(audio_path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(sample_rate)
                wav.writeframes(samples.tobytes())
            flags = _speech_activity(audio_path, 30)
        self.assertEqual(len(flags), 30)
        self.assertFalse(any(flags[:10]))
        self.assertTrue(all(flags[-10:]))

    def test_bank_rates_remain_bank_scenes(self):
        self.assertEqual(
            semantic("La banque propose un prêt immobilier.", "Crédit et taux."),
            "bank",
        )


class CompositionRegressionTests(unittest.TestCase):
    def test_internal_editorial_labels_are_never_rendered(self):
        from motion_scene import render_motion_scene
        source = inspect.getsource(render_motion_scene)
        self.assertNotIn("role_color", source)
        self.assertNotIn('text(d,kind,', source)
        self.assertIn("# No editorial beat labels are rendered on screen.", source)

    def test_internal_stage_names_are_not_rendered(self):
        from motion_scene import draw_reference_layout, render_motion_scene
        reference = inspect.getsource(draw_reference_layout)
        renderer = inspect.getsource(render_motion_scene)
        self.assertNotIn("kind.upper()", reference)
        self.assertNotIn('tag(d,"TRANSACTION"', renderer)
        forbidden = ("TRANSACTION", "CONTEXT", "EXAMPLE", "CONCEPT", "EXPLANATION", "CONSEQUENCE", "KEY TAKEAWAY", "SAVINGS")
        for label in forbidden:
            with self.subTest(label=label):
                self.assertNotIn('tag(d,"' + label + '"', renderer)

    def test_cta_does_not_repeat_the_spoken_phrase_as_a_second_header(self):
        from motion_scene import render_motion_scene
        source = inspect.getsource(render_motion_scene)
        self.assertIn('if specific_visual != "finance" and kind != "CALL TO ACTION":', source)

    def test_intro_tag_is_safe_and_outro_card_avoids_redundant_cta(self):
        from motion_scene import render_motion_scene
        source = inspect.getsource(render_motion_scene)
        self.assertIn('tag(d,"WEALTH FACTORY",165,680,t,ORANGE)', source)
        self.assertIn('text(d,"PRACTICAL BUSINESS"', source)
        self.assertNotIn('tag(d,"TAKE THE NEXT STEP"', source)


if __name__ == "__main__":
    unittest.main()
