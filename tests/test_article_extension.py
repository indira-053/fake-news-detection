import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from train_article_extension import split_fakes


class AdditionalCorpusTests(unittest.TestCase):
    def test_source_holdout_also_excludes_shared_events_and_long_headlines(self):
        rows = []
        for publisher in range(15):
            for story in range(3):
                rows.append({
                    "text": f"Distinct article from publisher {publisher} about story {story}",
                    "rating": "mostly true", "publisher": str(publisher),
                    "title": ("The same syndicated headline on several news sites" if story == 0
                              else f"Article about the meeting in district {publisher} on day {story}"),
                    "event": ("day", "shared" if story == 1 else (publisher, story)),
                })
        train, validation, test, _ = split_fakes(rows, set(), set())
        self.assertTrue(train and validation and test)
        for a, b in ((train, validation), (train, test), (validation, test)):
            for key in ("publisher", "event", "title"):
                self.assertTrue({r[key] for r in a}.isdisjoint({r[key] for r in b}), key)
