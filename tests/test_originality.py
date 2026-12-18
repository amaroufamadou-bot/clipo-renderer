import tempfile
import unittest
from pathlib import Path

from wealth_factory.originality import check_episode_originality, overlap_score


class OriginalityGateTests(unittest.TestCase):
    def test_exact_reuse_is_detected(self):
        narration = " ".join(["the same original explanation"] * 20)
        self.assertGreater(overlap_score(narration, narration), 0.99)

    def test_distinct_scripts_have_low_overlap(self):
        first = "The central bank changes policy rates to influence borrowing costs and economic activity."
        second = "A small business can improve customer service by documenting repetitive tasks and testing simple workflows."
        self.assertLess(overlap_score(first, second), 0.28)

    def test_existing_near_duplicate_blocks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            episode = root / "episode-01"
            episode.mkdir()
            narration = " ".join(["A careful explanation of the same financial mechanism"] * 12)
            (episode / "script-en.md").write_text(narration, encoding="utf-8")
            brief = {
                "episode_id": "episode-02",
                "hook": "A new hook that is distinct.",
                "beats": [{"narration": narration}],
                "cta": "A useful close."
            }
            errors = check_episode_originality(brief, root)
            self.assertTrue(any("near-duplicate" in error for error in errors))

    def test_empty_archive_does_not_block_original_work(self):
        with tempfile.TemporaryDirectory() as temp:
            brief = {
                "episode_id": "episode-01",
                "hook": "A clear question for viewers.",
                "beats": [{"narration": " ".join(["An original explanation with practical detail"] * 8)}],
                "cta": "Try one practical step."
            }
            self.assertEqual(check_episode_originality(brief, Path(temp)), [])


if __name__ == "__main__":
    unittest.main()
