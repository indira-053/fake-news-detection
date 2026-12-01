import unittest

from newscheck.evidence import search_reviews


class EvidenceLookupTest(unittest.TestCase):
    def test_exact_and_negated_claim(self):
        source = "In a letter to Steve Jobs, Sean Connery refused to appear in an apple commercial."
        exact = search_reviews(source, limit=1)[0]
        self.assertEqual(exact["match"], "same wording")
        self.assertEqual(exact["publisher"], "checkyourfact.com")
        self.assertEqual(exact["rating"], "Refuted")
        negation = source.replace("refused", "did not refuse")
        related = search_reviews(negation, limit=1)[0]
        self.assertEqual(related["match"], "related wording")
        self.assertEqual(related["claim"], source)

    def test_changed_year_stays_related(self):
        source = "Choluteca bridge withstood a hurricane in 1998 but the river changed course and no longer flows under the bridge."
        hit = search_reviews(source.replace("1998", "2026"), limit=1)[0]
        self.assertEqual(hit["match"], "related wording")
        self.assertEqual(hit["claim"], source)

    def test_uncovered_claim(self):
        self.assertEqual(
            search_reviews(
                "In 2026 the local Riverview County library extended its Thursday opening hours."
            ),
            [],
        )
        self.assertEqual(search_reviews("  "), [])
