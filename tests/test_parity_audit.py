import unittest
from pathlib import Path


class ParityAuditTests(unittest.TestCase):
    def test_feature_credits_match_published_portfolio_score(self):
        audit = (Path(__file__).resolve().parents[1] / "FACeless_PARITY_AUDIT.md").read_text(encoding="utf-8")
        credits = []
        for line in audit.splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) == 5 and cells[1].isdigit() and cells[3] in {"Partial", "Implemented", "Missing"} and cells[4].isdigit():
                credits.append(int(cells[4]))
        self.assertTrue(credits, "No capability rows found in parity audit")
        score = sum(credits)
        self.assertEqual(score, 58)
        self.assertIn(f"**{score}/100**", audit)
        self.assertIn(f"**{score} / 100**", audit)


if __name__ == "__main__":
    unittest.main()