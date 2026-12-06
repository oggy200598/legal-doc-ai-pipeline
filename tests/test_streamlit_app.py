from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


class StreamlitTests(unittest.TestCase):
    def test_sample_mock_and_review_reset(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py"))
        app.run(timeout=30)
        self.assertFalse(app.exception)
        app.checkbox[0].check().run()
        self.assertFalse(app.exception)
        app.button[0].click().run()
        self.assertIn("Offline preview", app.session_state["summary"])
        app.radio[0].set_value("API").run()
        self.assertTrue(app.button[0].disabled)
        app.checkbox(key="reviewed").check().run()
        self.assertFalse(app.button[0].disabled)
        app.text_area(key="manual").set_value("Example Client Ltd.").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button[0].disabled)
        self.assertNotIn("Example Client Ltd.", app.text_area[2].value)
        self.assertNotIn("summary", app.session_state)


if __name__ == "__main__":
    unittest.main()
