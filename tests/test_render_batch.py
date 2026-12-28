import json
import unittest

from scripts import render_batch


class BatchInputTests(unittest.TestCase):
    def test_explicit_json_batch_is_used(self):
        batch = [{"title": "Test", "format": "short"}]
        self.assertEqual(render_batch.load_batch(json.dumps(batch)), batch)

    def test_empty_input_uses_default_batch(self):
        batch = render_batch.load_batch("")
        self.assertGreaterEqual(len(batch), 1)
        self.assertLessEqual(len(batch), render_batch.MAX_BATCH)
        self.assertTrue(all(item.get("format", "short") == "short" for item in batch))

    def test_rejects_long_form_until_native_landscape_renderer_exists(self):
        with self.assertRaises(SystemExit) as caught:
            render_batch.load_batch(json.dumps([{"title": "Long", "format": "long-form"}]))
        self.assertIn("vrai rendu paysage 16:9", str(caught.exception))

    def test_rejects_non_object_batch_items(self):
        with self.assertRaises(SystemExit):
            render_batch.load_batch(json.dumps(["not an object"]))


class EditorialQualityTests(unittest.TestCase):
    def test_sentence_count_splits_on_whitespace_after_punctuation(self):
        result = render_batch.editorial_quality(
            "Titre de test",
            "Voici une accroche assez précise pour ce test.",
            "Première phrase. Deuxième phrase ! Troisième phrase ?",
            "Abonne-toi pour la suite.",
            "short",
        )
        self.assertEqual(result["sentence_count"], 3)


if __name__ == "__main__":
    unittest.main()
