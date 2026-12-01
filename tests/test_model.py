import unittest

from newscheck.model import classify, normalize_text


class ScreeningTests(unittest.TestCase):
    def test_dateline_cleanup_keeps_meaningful_numbers_and_negation(self):
        self.assertEqual(normalize_text("LONDON (Reuters) - The council did not approve 12 projects."),
                         "the council did not approve 12 projects.")

    def test_short_and_unseen_vocabulary_abstain(self):
        for text in ("", "A small headline", "zyxwvuts " * 40):
            self.assertEqual(classify(text)["label"], "Uncertain")

    def test_saved_model_is_deterministic_for_new_text(self):
        article = ("The county council released its meeting minutes on Thursday. "
                   "The report includes the timetable for road repairs and lists the funding "
                   "allocations that councillors approved at the meeting.")
        first = classify(article)
        self.assertEqual(first, classify(article))
        self.assertIn(first["label"], {"Likely fake", "Likely real", "Uncertain"})
        self.assertGreaterEqual(first["word_count"], 20)


if __name__ == "__main__":
    unittest.main()
