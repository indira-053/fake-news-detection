import copy
import unittest
from unittest.mock import patch

from scripts import evaluate_verification as evaluation


class VerificationEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.pack = evaluation.read(evaluation.PILOT)
        self.key = evaluation.read(evaluation.PILOT_KEY)

    def test_overlength_is_inconclusive_and_other_validation_errors_propagate(self):
        with patch.object(
            evaluation, "compare_passage", side_effect=ValueError("exceed the 512-token limit.")
        ):
            self.assertEqual(evaluation.suggestion("claim", "paragraph"), "inconclusive")
        with patch.object(evaluation, "compare_passage", side_effect=ValueError("bad input")):
            with self.assertRaisesRegex(ValueError, "bad input"):
                evaluation.suggestion("claim", "")

    def test_known_claim_or_source_rejected(self):
        pack = copy.deepcopy(self.pack)
        pack["claims"][0]["claim"] = evaluation.read(evaluation.INDEX_PATH)["records"][0]["claim"]
        with self.assertRaisesRegex(ValueError, "already indexed"):
            evaluation.validated_pool(pack)
        pack = copy.deepcopy(self.pack)
        pack["sources"][0]["url"] = evaluation.source_articles()[0]["url"]
        with self.assertRaisesRegex(ValueError, "overlaps"):
            evaluation.validated_pool(pack)

    def test_future_documents_are_outside_the_prediction_pool(self):
        with patch.object(evaluation, "suggestion", return_value="inconclusive"):
            predictions = evaluation.predict(self.pack)
        for name in ["loans-level", "sydney-margin", "ofcom-coverage"]:
            self.assertGreaterEqual(predictions["rows"][name]["eligible_passages"], 1)
        self.assertLess(
            predictions["rows"]["loans-level"]["eligible_passages"],
            predictions["rows"]["ofcom-coverage"]["eligible_passages"],
        )
        predictions["rows"]["loans-level"]["citations"] = ["ofcom-gigabit-coverage"]
        with self.assertRaisesRegex(ValueError, "future-dated"):
            evaluation.score(self.pack, self.key, predictions)

    def test_reviewer_needs_right_direction_and_evidence(self):
        reviews = []
        for claim in self.pack["claims"]:
            reviews.append(
                {"claim": claim["claim"], "reviewer_decision": "Insufficient evidence", "citations": []}
            )
        source = self.pack["sources"][0]
        reviews[0].update(reviewer_decision="Supported", citations=[source])
        reviews[1].update(
            reviewer_decision="Refuted", citations=[{**source, "text": "A different assertion"}]
        )
        actual = evaluation.score(
            self.pack, self.key, evaluation.reviewer_predictions(self.pack, reviews)
        )
        self.assertEqual(
            (actual["correct_with_citation"], actual["decisive"], actual["total"]), (1, 2, 9)
        )
        self.assertAlmostEqual(actual["cited_precision"], 0.5)
        self.assertAlmostEqual(actual["coverage"], 2 / 9)
        with self.assertRaisesRegex(ValueError, "Every frozen claim"):
            evaluation.reviewer_predictions(self.pack, reviews[1:])
        with self.assertRaisesRegex(ValueError, "one reviewer"):
            evaluation.reviewer_predictions(self.pack, reviews + [reviews[0]])

    def test_changing_the_cohort_after_recording_is_detected(self):
        with patch.object(evaluation, "suggestion", return_value="inconclusive"):
            predictions = evaluation.predict(self.pack)
        self.pack["claims"][0]["claim"] += " Additional wording."
        with self.assertRaisesRegex(ValueError, "has changed"):
            evaluation.score(self.pack, self.key, predictions)
