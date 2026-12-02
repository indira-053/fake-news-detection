from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from newscheck.reviews import save_review, saved_reviews


class HumanReviewTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "private" / "reviews.sqlite3"
        config = patch.dict("os.environ", NEWSCHECK_REVIEW_DB=str(self.path))
        config.start()
        self.addCleanup(config.stop)
        self.claim = "The project is complete."
        self.citation = {"url": "https://example.org/report", "text": "Construction finished today.",
                         "published": "2026-11-30", "origin": "Fetched source document", "publisher": "example.org"}

    def test_no_review_file_created_until_a_valid_submission(self):
        self.assertEqual(saved_reviews(), [])
        for label, selected in [("Supported", []), ("Refuted", []),
                                ("Conflicting evidence", [self.citation, self.citation])]:
            with self.assertRaises(ValueError):
                save_review(self.claim, label, "Read the report.", selected)
        self.assertFalse(self.path.exists())
        save_review(self.claim, "Insufficient evidence", "The library has no applicable source.", [])
        self.assertEqual(saved_reviews()[0]["citations"], [])

    def test_retries_and_reopening_preserve_review_history(self):
        def submit(_):
            return save_review(self.claim, "Supported", "The report records completion.", [self.citation])
        with ThreadPoolExecutor(max_workers=3) as pool:
            ids = list(pool.map(submit, range(6)))
        self.assertEqual(len(set(ids)), 1)
        self.assertEqual(len(saved_reviews()), 1)
        second = dict(self.citation, text="Construction remains unfinished.")
        save_review(self.claim, "Conflicting evidence", "The two excerpts disagree.", [self.citation, second])
        records = saved_reviews()
        self.assertEqual(len(records), 2)
        self.assertEqual(len(records[0]["citations"]), 2)
        self.assertEqual(records[1]["citations"], [self.citation])
