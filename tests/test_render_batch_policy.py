import unittest

from scripts.render_batch import render_input_matches_brief


class BatchBriefBindingTests(unittest.TestCase):
    def setUp(self):
        self.approved = {
            "title": "A distinct title",
            "hook": "A specific opening hook",
            "script": "A sourced explanation with original analysis and practical value.",
            "cta": "Review the evidence and take one useful step.",
            "style": "editorial",
        }

    def test_exact_approved_content_passes(self):
        self.assertTrue(render_input_matches_brief(dict(self.approved), self.approved))

    def test_changed_script_is_blocked(self):
        item = dict(self.approved)
        item["script"] += " Subscribe now."
        self.assertFalse(render_input_matches_brief(item, self.approved))

    def test_changed_title_is_blocked(self):
        item = dict(self.approved)
        item["title"] = "A more clickable but unreviewed title"
        self.assertFalse(render_input_matches_brief(item, self.approved))

    def test_missing_cta_is_blocked(self):
        item = dict(self.approved)
        del item["cta"]
        self.assertFalse(render_input_matches_brief(item, self.approved))


if __name__ == "__main__":
    unittest.main()
