"""Enterprise-style Legal Document Anonymization & AI Summarization Portal."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st
from dotenv import load_dotenv

from src.anonymizer import anonymize, restore
from src.extractor import extract_text
from src.summarizer import summarize


def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2.5rem;
            max-width: 1320px;
        }
        div[data-testid="stMetric"] {
            background-color: #f8fafc;
            border: 1px solid #e2e8f0;
            padding: 0.9rem 1.1rem;
            border-radius: 10px;
        }
        .status-badge {
            display: inline-block;
            padding: 0.25rem 0.65rem;
            font-size: 0.8rem;
            font-weight: 600;
            border-radius: 999px;
            background-color: #ecfdf5;
            color: #065f46;
            border: 1px solid #a7f3d0;
            margin-bottom: 0.75rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    load_dotenv(Path(__file__).parent / ".env", override=False)
    st.set_page_config(
        page_title="LegalGuard AI | Document Anonymizer & Summarizer",
        page_icon="⚖️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_custom_css()

    # --- SIDEBAR: WORKSPACE CONTROLS & SECURITY SETTINGS ---
    with st.sidebar:
        st.header("⚖️ LegalGuard AI")
        st.caption("Privacy-First Legal Document Assistant")
        st.divider()

        st.subheader("1. Document Source")
        uploaded = st.file_uploader(
            "Upload contract (.pdf, .docx)",
            type=["pdf", "docx"],
            help="Text-based PDF or Word documents only.",
        )
        use_sample = st.checkbox(
            "Load sample service agreement",
            value=uploaded is None,
            disabled=uploaded is not None,
        )

        st.divider()
        st.subheader("2. Custom Redaction")
        manual = st.text_area(
            "Additional terms to mask (one per line)",
            placeholder="e.g.\nApex Vietnam\nProject Apollo",
            height=110,
            help="Case-sensitive exact match replacement.",
            key="manual",
        )

    # --- MAIN HEADER ---
    st.markdown('<span class="status-badge">🔒 Local PII Redaction Active</span>', unsafe_allow_html=True)
    st.title("Legal Document Review & AI Summarization")
    st.caption(
        "Extract contract clauses, redact sensitive client identifiers locally, and generate structured executive summaries."
    )

    # --- DOCUMENT LOADING ---
    if uploaded is not None:
        data, suffix, doc_name = uploaded.getvalue(), Path(uploaded.name).suffix.lower(), uploaded.name
    elif use_sample:
        path = Path(__file__).parent / "sample_docs" / "sample_contract.docx"
        if not path.exists():
            st.error("Sample file `sample_docs/sample_contract.docx` was not found.")
            return
        data, suffix, doc_name = path.read_bytes(), ".docx", "sample_contract.docx"
    else:
        for key in ("source_id", "source_text", "review_id", "reviewed", "summary", "restored_result"):
            st.session_state.pop(key, None)
        st.info("👈 Select the sample contract or upload a `.pdf` / `.docx` file from the left sidebar to begin.")
        return

    source_id = hashlib.sha256(suffix.encode() + data).hexdigest()
    if st.session_state.get("source_id") != source_id:
        st.session_state.pop("source_id", None)
        st.session_state.pop("source_text", None)
        st.session_state.pop("summary", None)
        st.session_state.pop("restored_result", None)
        try:
            with TemporaryDirectory(prefix="legal_doc_") as directory:
                temp_path = Path(directory) / ("document" + suffix)
                temp_path.write_bytes(data)
                text = extract_text(temp_path)
        except Exception:
            st.error("Unable to read the document. Verify file format, password protection, or whether OCR is required.")
            return
        st.session_state.source_id = source_id
        st.session_state.source_text = text

    values = [line.strip() for line in manual.splitlines() if line.strip()]
    sanitized_text, mapping = anonymize(st.session_state.source_text, manual_values=values)

    review_id = hashlib.sha256((source_id + sanitized_text).encode()).hexdigest()
    if st.session_state.get("review_id") != review_id:
        st.session_state.review_id = review_id
        st.session_state.reviewed = False
        st.session_state.pop("summary", None)
        st.session_state.pop("restored_result", None)

    # --- TOP KPI METRICS BAR ---
    m1, m2, m3 = st.columns(3)
    m1.metric("Active File", doc_name)
    m2.metric("Extracted Characters", f"{len(st.session_state.source_text):,}")
    m3.metric("PII Entities Masked", f"{len(mapping)}")
  

    st.write("")

    # --- STRUCTURED WORKFLOW TABS ---
    tab_review, tab_summary, tab_restore, tab_vault = st.tabs(
        [
            "Review",
            "Summary",
            "Restore",
            f"Mapping({len(mapping)})",
        ]
    )

    # TAB 1: SIDE-BY-SIDE COMPARISON
    with tab_review:
        st.warning(
            "Automated regex detection may miss unstructured entity names. Inspect the sanitized output on the right and add any missed terms in the sidebar."
        )
        left, right = st.columns(2, gap="medium")
        with left:
            st.markdown("**Original Extracted Text (Internal Only)**")
            st.text_area(
                "Original text",
                st.session_state.source_text,
                height=420,
                disabled=True,
                label_visibility="collapsed",
            )
        with right:
            st.markdown("**Sanitized Payload (Safe for LLM Processing)**")
            st.text_area(
                "Text to summarize",
                sanitized_text,
                height=420,
                disabled=True,
                label_visibility="collapsed",
            )

        st.download_button(
            "⬇️ Download Sanitized Text (.txt)",
            sanitized_text,
            file_name="anonymized.txt",
            mime="text/plain",
        )

    # TAB 4: LOCAL MAPPING TABLE
    with tab_vault:
        st.info("This lookup table stays strictly in your local session and is never transmitted to external AI providers.")
        if mapping:
            mapping_rows = [
                {"Placeholder Token": token, "Original Sensitive Value": original}
                for token, original in mapping.items()
            ]
            st.dataframe(mapping_rows, use_container_width=True, hide_index=True)
        else:
            st.caption("No sensitive identifiers matched the current rules.")

        st.download_button(
            "⬇️ Download Local Restoration Key (mapping.json)",
            json.dumps(mapping, ensure_ascii=False, indent=2),
            file_name="mapping.json",
            mime="application/json",
        )

    # TAB 2: AI SUMMARIZATION & REPORT EXPORT
    with tab_summary:
        st.info("Uses the API configured in .env. Only the reviewed text from Step 1 is sent.")
        st.checkbox(
            "I have reviewed the sanitized text and agree to send it to the configured API.",
            key="reviewed",
        )
        run_disabled = not st.session_state.reviewed
        if st.button("✨ Generate Executive Summary", type="primary", disabled=run_disabled, key="generate_summary"):
            st.session_state.pop("summary", None)
            st.session_state.pop("restored_result", None)
            try:
                with st.spinner("Analyzing sanitized contract clauses..."):
                    st.session_state.summary = summarize(sanitized_text, mode="api")
            except (OSError, ValueError, RuntimeError) as exc:
                st.error(str(exc))

        if "summary" in st.session_state:
            st.divider()
            st.markdown("### Executive Contract Brief")
            with st.container(border=True):
                # Render safely without executing untrusted Markdown links/images
                st.text(st.session_state.summary)

            st.download_button(
                "⬇️ Download Summary Report (.md)",
                st.session_state.summary,
                file_name="summary.md",
                mime="text/markdown",
            )

    # TAB 3: RESTORE LOCALLY USING THE CURRENT DOCUMENT'S MAPPING
    with tab_restore:
        st.info("Restore original values in the generated summary using the Mapping tab's data. No API call is made.")
        st.caption("Restoration replaces exact placeholder tokens only. It does not recover document formatting or information omitted from a summary.")
        content = st.session_state.get("summary")
        if content is None:
            st.info("Generate a summary in the Summary tab first.")
        if st.button("Restore original values", key="restore_values", disabled=content is None):
            restored_text = restore(content, mapping)
            st.session_state.restored_result = {
                "source": "Anonymized summary", "content": content, "text": restored_text,
            }
        result = st.session_state.get("restored_result")
        if result and result["source"] == "Anonymized summary" and result["content"] == content:
            st.warning("Restored output contains original sensitive information. Store and share it carefully.")
            st.text_area("Restored content", result["text"], height=420, disabled=True)
            st.download_button(
                "Download restored summary",
                result["text"],
                file_name="restored_summary.md",
                mime="text/markdown",
            )


if __name__ == "__main__":
    main()
