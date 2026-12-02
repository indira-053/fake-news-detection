import unittest

from newscheck.sources import article_sentences, find_source_notes, source_articles


class SourceLookupTests(unittest.TestCase):
    def test_changed_distance_returns_a_reading_lead_for_the_original_distance(self):
        metro = next(record for record in source_articles() if record["id"] == "bengaluru-pink-line")
        passage = metro["passages"][0]
        exact = find_source_notes(passage)[0]
        self.assertTrue(exact["exact"])
        matches = find_source_notes(passage.replace("7.5", "75"))
        self.assertTrue(matches)
        self.assertFalse(any(match["exact"] for match in matches))
        self.assertEqual(matches[0]["passage"], passage)
        ids = [match["article"]["id"] for match in matches]
        self.assertEqual(len(set(ids)), len(ids))

    def test_short_numeric_and_uncovered_queries(self):
        for query in ("", "2026 2025 1993", "Otterbridge library expanded its cider orchard."):
            self.assertEqual(find_source_notes(query), [])

    def test_sentence_selector_preserves_decimals_names_and_distinct_claims(self):
        first = "M. John Harrison wrote the winning book."
        second = "The elevated section is 7.5 kilometres long."
        self.assertEqual(article_sentences(f"Notes\n{first} {second}\n{first}"), [first, second])
