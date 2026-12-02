import unittest

from newscheck.evidence import search_reviews
from unittest.mock import patch


class EvidenceLookupTest(unittest.TestCase):
    def test_disagreement_visible_even_if_one_publisher_rating_is_repeated(self):
        claim = "The inspection was completed."
        rows = [{"claim": claim, "url": str(i), "rating": rating}
                for i, rating in enumerate(["Supported", "Supported", "Refuted"])]
        with patch("newscheck.evidence.exact_claims", return_value={claim.casefold(): rows}):
            result = search_reviews(claim, limit=2)
        self.assertEqual([r["rating"] for r in result], ["Supported", "Refuted"])
        self.assertTrue(all(r["ratings_disagree"] for r in result))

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
