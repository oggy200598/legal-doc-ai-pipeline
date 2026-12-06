"""Local interface: upload, review pseudonymization, then summarize."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st
from dotenv import load_dotenv

from src.anonymizer import anonymize
from src.extractor import extract_text
from src.summarizer import summarize


def main() -> None:
    load_dotenv(Path(__file__).parent / ".env", override=False)
    st.set_page_config(page_title="Legal Doc AI", layout="wide")
    st.title("Anonymize and summarize documents")
    st.caption("Text-based PDF or DOCX · Offline by default")
    st.warning("Automatic detection may miss sensitive information. Review the anonymized text and add any missed values before sending it to an API.")
    uploaded = st.file_uploader("Upload a document", type=["pdf", "docx"])
    use_sample = st.checkbox("Use sample contract", disabled=uploaded is not None)
    if uploaded is not None:
        data, suffix = uploaded.getvalue(), Path(uploaded.name).suffix.lower()
    elif use_sample:
        path = Path(__file__).parent / "sample_docs" / "sample_contract.docx"
        data, suffix = path.read_bytes(), ".docx"
    else:
        for key in ("source_id", "source_text", "review_id", "reviewed", "summary"):
            st.session_state.pop(key, None)
        st.info("Upload a document or select the sample contract to get started.")
        return

    source_id = hashlib.sha256(suffix.encode() + data).hexdigest()
    if st.session_state.get("source_id") != source_id:
        st.session_state.pop("source_id", None)
        st.session_state.pop("source_text", None)
        st.session_state.pop("summary", None)
        try:
            with TemporaryDirectory(prefix="legal_doc_") as directory:
                path = Path(directory) / ("document" + suffix)
                path.write_bytes(data)
                text = extract_text(path)
        except Exception:
            st.error("Unable to read the document. Check the file format, password protection, and whether OCR is needed.")
            return
        st.session_state.source_id = source_id
        st.session_state.source_text = text

    manual = st.text_area("Additional values to hide (one per line)",
                          help="Replaces all exact matches. Matching is case-sensitive.", key="manual")
    values = [line.strip() for line in manual.splitlines() if line.strip()]
    text, mapping = anonymize(st.session_state.source_text, manual_values=values)
    mode_label = st.radio("Summary mode", ["Mock offline", "API"], horizontal=True)
    mode = "api" if mode_label == "API" else "mock"
    review_id = hashlib.sha256((source_id + text + mode).encode()).hexdigest()
    if st.session_state.get("review_id") != review_id:
        st.session_state.review_id = review_id
        st.session_state.reviewed = False
        st.session_state.pop("summary", None)

    left, right = st.columns(2)
    with left:
        st.text_area("Original text", st.session_state.source_text, height=360, disabled=True)
    with right:
        st.text_area("Text to summarize", text, height=360, disabled=True)
    st.caption(f"Replaced {len(mapping)} unique values. Named entity recognition (NER) is not enabled.")
    st.download_button("Download anonymized text", text, file_name="anonymized.txt", mime="text/plain")
    with st.expander("Restoration mapping — contains sensitive original data"):
        st.caption("Store securely in a location you control. The mapping is not sent to the API.")
        st.download_button("Download mapping", json.dumps(mapping, ensure_ascii=False, indent=2),
                           file_name="mapping.json", mime="application/json")

    if mode == "api":
        st.info("API mode uses your .env configuration. Clicking Summarize sends the anonymized text to your API provider.")
        st.checkbox("I have reviewed the anonymized text and agree to send it to the API", key="reviewed")
    if st.button("Summarize", type="primary", disabled=mode == "api" and not st.session_state.reviewed):
        st.session_state.pop("summary", None)
        try:
            with st.spinner("Summarizing..."):
                st.session_state.summary = summarize(text, mode=mode)
        except (OSError, ValueError, RuntimeError) as exc:
            st.error(str(exc))
    if "summary" in st.session_state:
        st.subheader("Results")
        # Display untrusted output without loading Markdown images or links.
        st.text(st.session_state.summary)
        st.download_button("Download report", st.session_state.summary,
                           file_name="summary.md", mime="text/markdown")


if __name__ == "__main__":
    main()
