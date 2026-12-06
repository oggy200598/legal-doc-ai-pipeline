# LegalGuard AI — Legal Document AI Pipeline

Extract text from PDF/DOCX documents, replace detected sensitive information with reversible placeholders, summarize through an OpenAI-compatible API, and restore original values in the summary.

The Streamlit interface uses an API for summarization. The CLI also supports an offline mock preview. Detection uses regex and optional manual terms; NER and OCR are not included.

## Quick start

Requires Python 3.10 or later. Run from the project root in Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Copy the example only when first creating `.env`. Edit **`.env`**, not `.env.example`, with your credentials, then launch:

```powershell
.venv\Scripts\python.exe -m streamlit run streamlit_app.py --server.address 127.0.0.1
```

Open the URL printed in the terminal. The sample contract contains fictional test data. Reviewing text does not call the API; generating a summary does.

## API configuration

For OpenRouter, configure `.env`:

```dotenv
OPENAI_API_KEY=your_openrouter_api_key
OPENAI_BASE_URL=https://openrouter.ai/api/v1
OPENAI_MODEL=provider/model-id
MAX_INPUT_CHARS=60000
```

Replace `provider/model-id` with the exact ID from the [OpenRouter model catalog](https://openrouter.ai/models), not the display name. Model availability and free quotas can change. See the [OpenRouter developer guide](https://openrouter.ai/developers).

For OpenAI, use `https://api.openai.com/v1`, an OpenAI API key, and a model available to your account. Variable names remain `OPENAI_*` for compatible providers.

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Provider API key; required for summaries |
| `OPENAI_BASE_URL` | API base URL including its prefix; defaults to `https://api.openai.com/v1` |
| `OPENAI_MODEL` | Exact provider model ID; required for summaries |
| `MAX_INPUT_CHARS` | Maximum input characters for API requests; defaults to `60000` |

The code appends `/chat/completions` and reads `choices[0].message.content`. Do not append `/chat/completions` to the base URL yourself. Remote endpoints require HTTPS; local HTTP endpoints are allowed. Oversized inputs are rejected rather than truncated. Provider token limits may be lower than the character limit.

Restart Streamlit after changing `.env`. Existing process environment variables take precedence over `.env`.

## Streamlit workflow

Tabs appear in this order: **Review → Summary → Restore → Mapping(n)**.

1. **Review:** Upload a text-based PDF/DOCX or load the sample contract. Compare original and anonymized text. Enter missed values in the sidebar, one per line. Manual matching is exact and case-sensitive, and takes precedence over overlapping automatic matches.
2. **Summary:** Confirm that you reviewed the anonymized text, then generate a summary. Only that text is sent to the API; the original document and mapping are not sent. The prompt requests parties, purpose, obligations, amounts, dates, termination and stated risks in the document's language. Download `summary.md`.
3. **Restore:** Generate a summary first, then click **Restore original values** to preview and download `restored_summary.md`. This step only restores the summary and does not call the API.
4. **Mapping(n):** Inspect tokens and original values, and optionally download `mapping.json`. This file contains sensitive data.

Changing the document or anonymized text clears approval, the previous summary, and the restored result. Generating a new summary clears the previous restored result. There is no Mock/API selector in the interface.

The UI provides downloads rather than saving results to `output/`. Extracted text and mapping are processed in the Streamlit server session. On Community Cloud, this is the hosting server, not the visitor's computer. The application's temporary extraction file is deleted after use. No application-level database is included.

## Deploy on Streamlit Community Cloud

1. Push the project to GitHub without credentials.
2. Select your repository and branch on Streamlit Community Cloud, with **`streamlit_app.py`** as the entry point. Dependencies come from `requirements.txt`.
3. In **App Settings → Secrets**, add these top-level TOML values:

```toml
OPENAI_API_KEY = "your_new_openrouter_api_key"
OPENAI_BASE_URL = "https://openrouter.ai/api/v1"
OPENAI_MODEL = "provider/model-id"
MAX_INPUT_CHARS = "60000"
```

Replace placeholders, save, and restart. Do not place the values inside a TOML section. Streamlit exposes top-level secrets as environment variables, which the current code reads. See [Streamlit secrets management](https://docs.streamlit.io/develop/concepts/connections/secrets-management) and [deployment instructions](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

Keep real keys out of source code, `.env.example`, logs, screenshots and chat. `.env` and `.streamlit/secrets.toml` are ignored by Git. Ignoring a file does not remove previously committed secrets; revoke exposed keys. A public app can consume provider quota even when visitors cannot see the key.

## Command-line usage

Run the sample offline without an API key:

```powershell
.venv\Scripts\python.exe main.py
```

Mock output is a labeled extractive preview of the first nonempty lines, not an AI summary. To call the API:

```powershell
.venv\Scripts\python.exe main.py sample_docs/sample_contract.docx --mode api
.venv\Scripts\python.exe main.py path/to/contract.pdf --mode api --output-dir output
```

Each CLI run creates a unique directory under `output/` containing:

- `anonymized.txt`: extracted text with placeholders.
- `mapping.json`: sensitive placeholder-to-original-value mapping.
- `summary.md`: API summary or offline preview, on successful summarization.

If summarization fails, text and mapping remain available and the CLI exits with status 1. Original documents are not modified. The CLI sends immediately after automatic replacement; manual terms and review approval are features of the Streamlit interface.

## Restore saved output in Python

The helper can restore any text containing exact placeholders, including CLI output:

```python
import json
from pathlib import Path
from src.anonymizer import restore

run = Path("output/YOUR_RUN_DIRECTORY")
mapping = json.loads((run / "mapping.json").read_text(encoding="utf-8"))
summary = (run / "summary.md").read_text(encoding="utf-8")
restored_summary = restore(summary, mapping)
(run / "restored_summary.md").write_text(restored_summary, encoding="utf-8")
```

Restoration replaces exact tokens only. It cannot recover information omitted from a summary, tokens changed by the model, or original PDF/DOCX formatting.

## Limitations

- **Detection:** Regex recognizes emails, Vietnamese phone numbers, 12-digit IDs, and labeled names, addresses, identity numbers and bank accounts. Labels include `Name:`, `Representative:`, `Họ tên:`, `Đại diện:`, `Address:`, `Địa chỉ:`, `CCCD:`, `CMND:`, `Passport:`, `Bank account:` and `Số tài khoản:`. Use separate lines or semicolons between fields. Exact repetitions of detected values are replaced throughout the text.
- **Missed values:** Unlabeled names such as `Nguyen Gia Huy – Intern`, organizations, unusual identifiers and indirect identifiers may remain visible. Non-PII numbers may also match. Review and add manual terms before sending real documents. This is reversible pseudonymization, not guaranteed anonymization.
- **DOCX:** Includes paragraphs, tables, headers and footers. Text boxes, comments, footnotes, tracked changes and embedded objects are not fully supported.
- **PDF:** Uses the text layer. Scanned pages require external OCR. A document with a page lacking extractable text is rejected; complex reading order may be imperfect.
- **Storage:** Mapping and restored exports contain plaintext sensitive data. No automatic encryption is provided. API retention and processing depend on provider terms.
- **Summaries:** Model output can omit or misstate facts and requires human review. Summaries are document aids, not legal advice.

## Troubleshooting

| Issue | Check |
| --- | --- |
| `API mode requires OPENAI_API_KEY and OPENAI_MODEL` | Create `.env` beside `streamlit_app.py`, or set top-level Cloud Secrets; fill both variables and restart |
| HTTP `401` | Check provider URL, API key and revocation status |
| HTTP `402` or `429` | Check credits, free-model quotas and rate limits |
| Unknown model or unavailable endpoint | Copy the exact model ID and check current provider availability |
| Restore button disabled | Generate a summary first |
| Name remains visible | Add the exact value to manual redaction; NER is not implemented |
| Document cannot be read | Check format, encryption and whether OCR is required |

## Code and verification

| File | Responsibility |
| --- | --- |
| `streamlit_app.py` | Uploads, review, summary display, restoration and downloads |
| `src/extractor.py` | PDF/DOCX text extraction |
| `src/anonymizer.py` | Regex/manual replacement, stable tokens, mapping and `restore()` |
| `src/summarizer.py` | Summary prompt, API calls and CLI mock preview |
| `main.py` | CLI orchestration and output files |
| `sample_docs/sample_contract.docx` | Fictional demo fixture |
| `tests/` | Pipeline and Streamlit workflow tests |

Edit the system message in `src/summarizer.py` to change summary instructions. The model served by the API performs the summarization.

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests cover reversible replacements, repeated values, Vietnamese labels, manual overlap handling, DOCX tables and headers, PDF extraction and blank-page rejection, offline operation, API request formatting, review resets, and summary restoration. API calls are mocked; tests do not establish live provider access or model summary quality.
