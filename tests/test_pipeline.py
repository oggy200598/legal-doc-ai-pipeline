import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.anonymizer import anonymize, restore
from src.extractor import extract_text
from src.summarizer import summarize


class PipelineTests(unittest.TestCase):
    def test_round_trip_repeated_values_and_existing_tokens(self):
        text = ("[PERSON_001]\nName: Alex Example\nEmail: alex@example.com\n"
                "Phone: 0901234567\nCCCD: 012345678901\n"
                "Bank account: 1234567890123\nAlex Example called alex@example.com.")
        result, mapping = anonymize(text)
        self.assertEqual(restore(result, mapping), text)
        self.assertIn("[PERSON_001]", result)
        self.assertEqual(result.count("[PERSON_002]"), 2)
        self.assertEqual(len(mapping), 5)
        for value in mapping.values():
            self.assertNotIn(value, result)

    def test_vietnamese_labels(self):
        text = "Họ và tên: Nguyễn Văn An\nĐịa chỉ: 12 Đường Mẫu\nSố tài khoản: 1234567890123"
        result, mapping = anonymize(text)
        self.assertEqual(len(mapping), 3)
        self.assertEqual(restore(result, mapping), text)

    def test_manual_values_override_partial_matches(self):
        text = "Contact alex@example.com today. Contact alex@example.com today."
        result, mapping = anonymize(text, manual_values=["alex", "Contact alex@example.com"])
        self.assertNotIn("alex", result)
        self.assertEqual(len(mapping), 1)
        self.assertEqual(restore(result, mapping), text)

    def test_docx_includes_tables_and_header(self):
        from docx import Document
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.docx"
            doc = Document()
            doc.add_paragraph("Before")
            doc.add_table(rows=1, cols=1).cell(0, 0).text = "Inside"
            doc.add_paragraph("After")
            doc.sections[0].header.paragraphs[0].text = "Header"
            doc.save(path)
            text = extract_text(path)
            self.assertLess(text.index("Before"), text.index("Inside"))
            self.assertLess(text.index("Inside"), text.index("After"))
            self.assertIn("Header", text)

    def test_blank_pdf_is_rejected(self):
        from pypdf import PdfWriter
        with TemporaryDirectory() as directory:
            path = Path(directory) / "blank.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=612, height=792)
            writer.write(path)
            with self.assertRaisesRegex(ValueError, "OCR"):
                extract_text(path)

    def test_text_pdf(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        with TemporaryDirectory() as directory:
            path = Path(directory) / "text.pdf"
            writer = PdfWriter()
            page = writer.add_blank_page(width=612, height=792)
            font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                     NameObject("/Subtype"): NameObject("/Type1"),
                                     NameObject("/BaseFont"): NameObject("/Helvetica")})
            page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): writer._add_object(font)})})
            stream = DecodedStreamObject()
            stream.set_data(b"BT /F1 12 Tf 72 720 Td (Email: alex@example.com) Tj ET")
            page[NameObject("/Contents")] = writer._add_object(stream)
            writer.write(path)
            result, mapping = anonymize(extract_text(path))
            self.assertNotIn("alex@example.com", result)
            self.assertIn("alex@example.com", mapping.values())

    def test_mock_does_not_call_api(self):
        with patch("src.summarizer.urlopen") as request:
            self.assertIn("[PERSON_001]", summarize("Name: [PERSON_001]"))
            request.assert_not_called()

    def test_api_request_and_response(self):
        from io import BytesIO
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-key", "OPENAI_MODEL": "test-model",
                                      "OPENAI_BASE_URL": "https://example.org/v1"}, clear=True):
            with patch("src.summarizer.urlopen", return_value=BytesIO(json.dumps({
                "choices": [{"message": {"content": "Summary [PERSON_001]"}}]
            }).encode())) as request:
                self.assertEqual(summarize("Name: [PERSON_001]", mode="api"), "Summary [PERSON_001]\n")
                payload = json.loads(request.call_args.args[0].data)
                self.assertEqual(payload["messages"][1]["content"], "Name: [PERSON_001]")


if __name__ == "__main__":
    unittest.main()
