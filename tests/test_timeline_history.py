import json
import tempfile
import unittest
from pathlib import Path

from scripts.timeline_history import (
    HISTORY_NAME, empty_history, load_history, record_change, save_history, transition,
)


def snapshot(order, subtitles):
    return {
        "scene_manifest": [{"scene_id": item, "duration_seconds": 1.0} for item in order],
        "subtitles_srt": subtitles,
    }


class TimelineHistoryTests(unittest.TestCase):
    def test_record_undo_redo_round_trip_preserves_scene_order_and_subtitles(self):
        before = snapshot(["A", "B"], "A caption")
        after = snapshot(["B", "A"], "B caption")
        history = record_change(empty_history(), before)
        undo_target, after_undo = transition(history, "undo", after)
        self.assertEqual(undo_target, before)
        redo_target, after_redo = transition(after_undo, "redo", before)
        self.assertEqual(redo_target, after)
        self.assertEqual(after_redo["undo"], [before])
        self.assertEqual(after_redo["redo"], [])

    def test_new_edit_clears_redo_branch(self):
        first = snapshot(["A", "B"], "one")
        second = snapshot(["B", "A"], "two")
        third = snapshot(["A", "B"], "three")
        _, history = transition(record_change(empty_history(), first), "undo", second)
        history = record_change(history, third)
        self.assertEqual(len(history["undo"]), 1)
        self.assertEqual(history["redo"], [])

    def test_history_persists_atomically_and_is_readable(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            history = record_change(empty_history(), snapshot(["A"], "caption"))
            save_history(folder, history)
            self.assertTrue((folder / HISTORY_NAME).is_file())
            self.assertEqual(load_history(folder), history)
            self.assertFalse((folder / ".timeline-history.json.tmp").exists())

    def test_empty_stacks_and_invalid_directions_are_rejected(self):
        current = snapshot(["A"], "caption")
        with self.assertRaisesRegex(ValueError, "No timeline action"):
            transition(empty_history(), "undo", current)
        with self.assertRaises(ValueError):
            transition(empty_history(), "cancel", current)

    def test_corrupt_or_duplicate_scene_ids_are_rejected(self):
        bad = {"scene_manifest": [{"scene_id": "A"}, {"scene_id": "A"}], "subtitles_srt": ""}
        with self.assertRaises(ValueError):
            record_change(empty_history(), bad)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / HISTORY_NAME
            path.write_text(json.dumps({"version": 2, "undo": [], "redo": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_history(Path(tmp))


if __name__ == "__main__":
    unittest.main()
