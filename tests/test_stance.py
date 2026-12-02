import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from newscheck import stance


class PassageComparisonTests(unittest.TestCase):
    def test_missing_model_keeps_base_app_usable(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(stance, "MODEL_PATH", Path(directory)):
            stance._load.cache_clear()
            self.assertFalse(stance.stance_available())
            with self.assertRaisesRegex(RuntimeError, "setup_stance"):
                stance.compare_passage("A claim", "A source")
        stance._load.cache_clear()

    def test_missing_input_does_not_attempt_model_setup(self):
        with patch.object(stance, "_load") as load:
            for claim, passage in [("  ", "text"), ("claim", None)]:
                with self.assertRaises(ValueError):
                    stance.compare_passage(claim, passage)
            load.assert_not_called()

    def test_passage_is_premise_and_weak_prediction_stays_inconclusive(self):
        tokenizer, session = Mock(), Mock()
        pair = SimpleNamespace(ids=[1], attention_mask=[1], type_ids=[0])
        tokenizer.encode.return_value = pair
        session.get_inputs.return_value = [SimpleNamespace(name="input_ids")]
        session.run.return_value = [np.array([[0.0, 1.1, 0.0]])]
        labels = {0: "contradiction", 1: "entailment", 2: "neutral"}
        with patch.object(stance, "_load", return_value=(tokenizer, session, labels, 512)):
            self.assertEqual(stance.compare_passage("Claim", "Passage"), "Inconclusive")
            tokenizer.encode.assert_called_once_with("Passage", "Claim")
            pair.ids *= 513
            with self.assertRaisesRegex(ValueError, "512-token"):
                stance.compare_passage("Claim", "Passage")
            self.assertEqual(session.run.call_count, 1)
