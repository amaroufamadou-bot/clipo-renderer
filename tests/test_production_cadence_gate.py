import unittest

from scripts.build_episode import validate_production_assignment


class ProductionCadenceGateTests(unittest.TestCase):
    def test_video_three_must_be_experimental(self):
        errors = validate_production_assignment({}, 3, "STANDARD")
        self.assertTrue(any("must use EXPERIMENTAL" in error for error in errors))

    def test_experimental_requires_specific_note_and_value(self):
        errors = validate_production_assignment({}, 3, "EXPERIMENTAL")
        self.assertTrue(any("experiment_note" in error for error in errors))
        self.assertTrue(any("distinctive_value" in error for error in errors))

    def test_valid_experimental_assignment_passes(self):
        brief = {
            "experiment_note": "Use a first-person case study with a documentary structure.",
            "distinctive_value": "Show a worked example with transparent assumptions and trade-offs.",
        }
        self.assertEqual(validate_production_assignment(brief, 3, "EXPERIMENTAL"), [])

    def test_video_four_must_be_standard(self):
        self.assertEqual(validate_production_assignment({}, 4, "STANDARD"), [])


if __name__ == "__main__":
    unittest.main()
