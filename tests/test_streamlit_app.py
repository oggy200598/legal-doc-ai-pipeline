from pathlib import Path
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class StreamlitTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("src.summarizer.summarize", return_value="Summary for [PERSON_001]")
        self.api = patcher.start()
        self.addCleanup(patcher.stop)

    def test_api_and_review_reset(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py"))
        app.run(timeout=30)
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key="generate_summary").disabled)
        self.assertFalse(any(radio.label == "Processing mode" for radio in app.radio))
        self.api.assert_not_called()
        app.checkbox(key="reviewed").check().run()
        self.assertFalse(app.button(key="generate_summary").disabled)
        app.button(key="generate_summary").click().run()
        self.assertEqual(app.session_state["summary"], "Summary for [PERSON_001]")
        self.assertEqual(self.api.call_args.kwargs, {"mode": "api"})
        app.text_area(key="manual").set_value("Example Client Ltd.").run()
        self.assertFalse(app.exception)
        self.assertTrue(app.button(key="generate_summary").disabled)
        preview = next(area for area in app.text_area if area.label == "Text to summarize")
        self.assertNotIn("Example Client Ltd.", preview.value)
        self.assertNotIn("summary", app.session_state)

    def test_restore_summary_only(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "streamlit_app.py"))
        app.run(timeout=30)
        self.assertFalse(app.exception)
        self.assertFalse(any(radio.label == "Content to restore" for radio in app.radio))
        self.assertTrue(app.button(key="restore_values").disabled)
        app.checkbox(key="reviewed").check().run()
        app.button(key="generate_summary").click().run()
        app.button(key="restore_values").click().run()
        restored = app.session_state["restored_result"]["text"]
        self.assertIn("Alex Example", restored)
        self.assertNotIn("[PERSON_", restored)
        app.text_area(key="manual").set_value("Example Client Ltd.").run()
        self.assertNotIn("restored_result", app.session_state)
        self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
