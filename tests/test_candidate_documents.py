import unittest
from urllib.parse import urlsplit

from newscheck.candidates import candidate_documents, find_candidates
from newscheck.sources import find_source_notes, source_articles


class CandidateDocumentsTest(unittest.TestCase):
    def test_candidate_search_supplies_source_text_for_specific_detail(self):
        results = find_candidates("How far is the Ophiuchus galaxy cluster from Earth?")
        self.assertEqual(urlsplit(results[0]["url"]).hostname, "www.nasa.gov")
        self.assertIn("390 million", results[0]["passage"])
        self.assertEqual(results[0]["published"], "2020-02-27")
        self.assertIn("278.json", results[0]["provenance"])
        self.assertEqual(find_candidates("Where is it?"), [])
        self.assertEqual(find_candidates("Ophiuchus galaxy", limit=0), [])

    def test_returns_original_excerpts_without_annotations(self):
        for document in candidate_documents():
            self.assertTrue(document["passage"])
            self.assertLessEqual(len(document["passage"].split()), 25)
            self.assertNotIn(document["search_type"], {"gold", "answer", "provenance"})
            self.assertFalse({"rating", "verdict", "justification"} & document.keys())

    def test_source_quote_belongs_to_the_selected_note(self):
        for article in source_articles():
            excerpt = article["excerpt"]
            self.assertTrue(0 < len(excerpt["text"].split()) <= 25)
            cited = article["passages"][excerpt["passage_index"]]
            same = find_source_notes(cited)[0]
            self.assertEqual(same["quote"], excerpt["text"])
            other = next(s for s in article["passages"] if s != cited)
            self.assertEqual(find_source_notes(other)[0]["quote"], "")


if __name__ == "__main__":
    unittest.main()
