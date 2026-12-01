import unittest
from pathlib import Path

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
