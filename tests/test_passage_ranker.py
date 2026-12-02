import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from newscheck import passage_ranker as ranker


class PassageRankerTests(unittest.TestCase):
    def tearDown(self):
        ranker._weights.cache_clear()

    def test_returns_positions_and_preserves_ties(self):
        claim = "The gallery will close for eight months."
        passage = "The gallery will close for eight months during building repairs."
        candidates = ["", passage, "Mountain biking trails reopened.", passage]
        order = ranker.rank_passages(claim, candidates)
        self.assertEqual(order[:2], [1, 3])
        self.assertEqual(sorted(order), list(range(4)))
        self.assertEqual(ranker.rank_passages("  ", candidates), list(range(4)))
        self.assertEqual(ranker.rank_passages(claim, []), [])

    def test_overlapping_contradiction_can_be_relevant(self):
        sources = [
            "The museum will close for two months.",
            "Trains will run every ten minutes.",
        ]
        self.assertEqual(ranker.rank_passages("The museum will close for nine months.", sources)[0], 0)

    def test_missing_weights_use_lexical_baseline(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(ranker, "MODEL_PATH", Path(temp) / "missing.json"):
                ranker._weights.cache_clear()
                self.assertEqual(ranker._weights().tolist(), [1] + [0] * (len(ranker.FEATURES) - 1))
                self.assertEqual(ranker.rank_passages("train tickets", ["harbour hours", "train tickets"]), [1, 0])

    def test_empty_candidates_retain_input_order(self):
        self.assertEqual(ranker.rank_passages("ticket", ["", ""]), [0, 1])
