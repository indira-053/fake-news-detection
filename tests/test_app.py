import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class DashboardTests(unittest.TestCase):
    def test_dashboard_loads_and_screens_pasted_text(self):
        path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(path)).run(timeout=30)
        self.assertFalse(app.exception)
        article = ("The town published the minutes of a meeting about a new cycle path. "
                   "Residents can see the proposed route and send comments before the next hearing.")
        app.text_area(key="pasted_article").set_value(article).run()
        next(button for button in app.button if button.label == "Screen article").click().run()
        self.assertFalse(app.exception)
        self.assertIn(app.session_state["screening"][1]["label"], {"Likely fake", "Likely real", "Uncertain"})
        cards = [m for m in app.tabs[0].markdown if '<section class="result"' in m.value]
        self.assertEqual(len(cards), 2)
        self.assertIn("Article prediction", cards[0].value)
        self.assertIn("Claim evidence", cards[1].value)
        self.assertFalse(any('class="result-status"' in m.value
                             for expander in app.tabs[0].expander for m in expander.markdown))
        app.text_area(key="pasted_article").set_value("A different article.").run()
        self.assertFalse(any("Article prediction" in m.value for m in app.tabs[0].markdown))

    def test_switching_article_statement_changes_its_evidence(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=30)
        known = "Bengaluru’s first operational Pink Line section covers 7.5 km from Kalena Agrahara to Tavarekere."
        changed = known.replace("7.5", "75")
        app.text_area(key="pasted_article").set_value(known + " " + changed).run()
        next(button for button in app.button if button.label == "Screen article").click().run()
        self.assertTrue(any("Matches a dated source note" in m.value for m in app.markdown))
        app.selectbox(key="screened_statement").select(changed).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Related sources found" in m.value for m in app.markdown))
        self.assertTrue(any("Read original source" in m.value for m in app.markdown))
        self.assertFalse(any("Matches a dated source note" in m.value for m in app.markdown))

    def test_archived_rating_is_only_displayed_for_the_original_claim(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=30)
        original = "In a letter to Steve Jobs, Sean Connery refused to appear in an apple commercial."
        for text, show_rating in [(original, True), (original.replace("refused", "agreed"), False)]:
            app.text_area(key="lookup_claim").set_value(text).run()
            next(button for button in app.button if button.label == "Find evidence").click().run()
            self.assertFalse(app.exception)
            self.assertEqual(any("Archived assessment for this wording" in m.value for m in app.markdown),
                             show_rating)
            self.assertTrue(any("Read published fact-check" in m.value for m in app.markdown))

    def test_unavailable_archive_still_allows_primary_source_results(self):
        with patch("newscheck.evidence.search_reviews", side_effect=OSError("unavailable")):
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=30)
            app.text_area(key="lookup_claim").set_value("Carlos Alcaraz won the ATP Finals in Turin.").run()
            next(button for button in app.button if button.label == "Find evidence").click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Related sources found" in m.value for m in app.markdown))
            self.assertTrue(any("archive is unavailable" in w.value for w in app.warning))
