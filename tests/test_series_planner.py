import unittest

from wealth_factory.series_planner import build_series_plan, render_markdown


class SeriesPlannerTests(unittest.TestCase):
    def candidates(self):
        return [
            {"title": "Construire son budget", "pillar": "personal-finance", "score": 90, "url": "https://example.com/a"},
            {"title": "Lancer une petite entreprise", "pillar": "business-building", "score": 85, "url": "https://example.com/b"},
            {"title": "Comprendre les intérêts", "pillar": "financial-literacy", "score": 80, "url": "https://example.com/c"},
            {"title": "Développer ses compétences", "pillar": "income-skills", "score": 75, "url": "https://example.com/d"},
        ]

    def test_builds_calendar_and_rotates_formats(self):
        plan = build_series_plan(self.candidates(), "2027-01-01", cadence_days=2)
        self.assertEqual([x["planned_date"] for x in plan["episodes"]],
                         ["2027-01-01", "2027-01-03", "2027-01-05", "2027-01-07"])
        self.assertEqual([x["format"] for x in plan["episodes"]],
                         ["SHORT", "LONG", "SHORT", "LONG"])

    def test_diversifies_adjacent_pillars_when_possible(self):
        plan = build_series_plan(self.candidates(), "2027-01-01", episode_count=4)
        pillars = [x["pillar"] for x in plan["episodes"]]
        self.assertTrue(all(a != b for a, b in zip(pillars, pillars[1:])))

    def test_deduplicates_against_existing_and_candidate_titles(self):
        candidates = self.candidates() + [
            {"title": "Construire son budget !", "pillar": "personal-finance", "score": 99}
        ]
        with self.assertRaisesRegex(ValueError, "Not enough distinct candidates"):
            build_series_plan(candidates, "2027-01-01", episode_count=4,
                              existing_titles=["Comprendre les intérêts"])

    def test_plan_never_claims_fact_check_or_publication(self):
        plan = build_series_plan(self.candidates(), "2027-01-01", episode_count=2)
        self.assertTrue(plan["safety"]["research_candidates_are_not_fact_checked"])
        self.assertEqual(plan["safety"]["publication"], "NOT_PUBLISHED")
        self.assertTrue(all(x["human_review_required"] for x in plan["episodes"]))

    def test_markdown_calendar_has_review_warning(self):
        plan = build_series_plan(self.candidates(), "2027-01-01", episode_count=2)
        markdown = render_markdown(plan)
        self.assertIn("calendrier de série", markdown)
        self.assertIn("ne publie rien", markdown)

    def test_invalid_parameters_are_rejected(self):
        for date, cadence in (("bad-date", 2), ("2027-01-01", 0)):
            with self.subTest(date=date, cadence=cadence), self.assertRaises(ValueError):
                build_series_plan(self.candidates(), date, cadence_days=cadence)
        with self.assertRaises(ValueError):
            build_series_plan([], "2027-01-01")


if __name__ == "__main__":
    unittest.main()
