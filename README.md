# Legal Document AI Pipeline

A small Python pipeline that extracts text from PDF and DOCX files, replaces recognizable personal data with stable placeholders, and produces a Markdown summary. Runs offline by default.

## Quick start

Requires Python 3.10 or later. Run commands from the project root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

The included `sample_docs/sample_contract.docx` uses fictional data for testing. Mock mode makes no network calls and creates an extractive preview, not an AI summary.

## Streamlit interface

```powershell
python -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Upload PDF/DOCX or select the sample contract. Compare original and pseudonymized text, add exact values to hide (one per line), then summarize through the API configured in `.env`. The interface has no mode selector and requires a review checkbox before sending. Changing the document or anonymized text clears that approval and the previous summary. Download text, mapping and summary separately. Manual matching is case-sensitive. This interface adds manual review, not NER. Run locally for sensitive documents; temporary uploads are deleted after extraction, while extracted text remains in session memory. The CLI still supports offline mock runs.

## API mode

The **Restore** tab restores only the generated summary. Generate a summary first, then click **Restore original values** to preview and download `restored_summary.md`. This uses the current document's mapping locally, without an API call. Exact tokens are restored; altered tokens, omitted summary details, and original document formatting cannot be recovered. Restored downloads contain sensitive data.

```powershell
Copy-Item .env.example .env
# Edit .env with your provider's API key, base URL and model.
python main.py sample_docs/sample_contract.docx --mode api
python main.py path/to/contract.pdf --output-dir output
```

`OPENAI_BASE_URL` must include the API prefix (for example, `/v1`). The endpoint must support `POST /chat/completions` and return `choices[0].message.content`. Remote endpoints require HTTPS; local HTTP endpoints are allowed. Only the pseudonymized text is sent. Inputs above `MAX_INPUT_CHARS` are rejected rather than silently truncated. Provider context limits may be lower. Errors do not print API response bodies.

## Results and restoration

Each run creates a new directory under `output/`:

- `anonymized.txt`: extracted plain text with PII placeholders.
- `mapping.json`: placeholder-to-original-value mapping. **Contains sensitive data; keep local and protect access.**
- `summary.md`: API summary or labeled offline preview.

If summarization fails, the local text and mapping remain available; the CLI exits with status 1. Original documents are never modified. Restore extracted text locally:

```python
import json
from pathlib import Path
from src.anonymizer import restore

run = Path("output/YOUR_RUN_DIRECTORY")
mapping = json.loads((run / "mapping.json").read_text(encoding="utf-8"))
original_text = restore((run / "anonymized.txt").read_text(encoding="utf-8"), mapping)
```

Restoration recovers extracted text, not original DOCX/PDF formatting. Repeated recognized values use the same placeholder. Existing placeholder-like text is preserved.

## Detection and extraction limits

Regex detects email addresses, Vietnamese phone numbers, 12-digit IDs, and labeled names, addresses, identity numbers and bank accounts. Supported labels include `Name:`, `Full name:`, `Representative:`, `Họ tên:`, `Đại diện:`, `Address:`, `Địa chỉ:`, `CCCD:`, `CMND:`, `Passport:`, `Số tài khoản:` and `Bank account:`. Put labeled values on separate lines or separate fields with semicolons. Exact repetitions of detected values are replaced throughout the text.

This is reversible pseudonymization, not guaranteed anonymization. Regex can miss unlabeled names, unusual identifiers, organizations, and indirect identifiers; it can also match non-PII numbers. Review `anonymized.txt` locally before enabling API mode on real documents. API mode sends immediately after automatic replacement. The mapping is stored as plaintext and is not automatically encrypted or deleted. `.gitignore` prevents normal tracking, but does not remove files already tracked.

DOCX extraction includes body paragraphs, tables, headers and footers. Text boxes, comments, footnotes, tracked changes and embedded objects are not fully supported. PDF extraction uses its text layer; scanned pages need OCR, and complex reading order may be imperfect. A PDF with a page lacking extractable text is rejected. No OCR is included.

The model receives an instruction to ignore commands inside the contract, but model output still requires human review. Summaries are document aids and do not constitute legal advice.

## Verification

```powershell
python -m unittest discover -s tests -v
```

Tests cover reversible replacements, repeated values, Vietnamese labels, DOCX tables and headers, blank PDF rejection, offline operation, and the API request/response contract using a mocked HTTP response. They do not call a real provider.

## Project structure

```text
sample_docs/sample_contract.docx
output/
src/__init__.py
src/extractor.py
src/anonymizer.py
src/summarizer.py
main.py
streamlit_app.py
requirements.txt
.env.example
.gitignore
README.md
```
