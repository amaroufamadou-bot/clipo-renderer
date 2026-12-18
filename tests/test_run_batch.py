import tempfile
import unittest
from pathlib import Path

from scripts.run_batch import discover_inputs


class BatchDiscoveryTests(unittest.TestCase):
    def test_discovers_only_top_level_json_files_in_stable_order(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "b.json").write_text("{}", encoding="utf-8")
            (root / "a.json").write_text("{}", encoding="utf-8")
            (root / "notes.txt").write_text("not a brief", encoding="utf-8")
            (root / "nested").mkdir()
            (root / "nested" / "c.json").write_text("{}", encoding="utf-8")
            self.assertEqual([p.name for p in discover_inputs(root)], ["a.json", "b.json"])

    def test_empty_folder_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(discover_inputs(Path(folder)), [])


if __name__ == "__main__":
    unittest.main()
