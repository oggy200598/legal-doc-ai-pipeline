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
    st.title("Ẩn danh và tóm tắt tài liệu")
    st.caption("PDF có lớp văn bản hoặc DOCX · Mặc định chạy offline")
    st.warning("Regex có thể bỏ sót dữ liệu. Hãy kiểm tra bản đã ẩn và bổ sung thông tin trước khi gửi API.")
    uploaded = st.file_uploader("Tải tài liệu", type=["pdf", "docx"])
    use_sample = st.checkbox("Dùng hợp đồng mẫu", disabled=uploaded is not None)
    if uploaded is not None:
        data, suffix = uploaded.getvalue(), Path(uploaded.name).suffix.lower()
    elif use_sample:
        path = Path(__file__).parent / "sample_docs" / "sample_contract.docx"
        data, suffix = path.read_bytes(), ".docx"
    else:
        for key in ("source_id", "source_text", "review_id", "reviewed", "summary"):
            st.session_state.pop(key, None)
        st.info("Tải tài liệu hoặc chọn hợp đồng mẫu để bắt đầu.")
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
            st.error("Không đọc được tài liệu. Kiểm tra định dạng, mật khẩu và lớp văn bản/OCR.")
            return
        st.session_state.source_id = source_id
        st.session_state.source_text = text

    manual = st.text_area("Thông tin cần ẩn thêm (mỗi dòng một giá trị)",
                          help="Thay mọi lần xuất hiện trùng chính xác, có phân biệt hoa thường.", key="manual")
    values = [line.strip() for line in manual.splitlines() if line.strip()]
    text, mapping = anonymize(st.session_state.source_text, manual_values=values)
    mode_label = st.radio("Chế độ tóm tắt", ["Mock offline", "API"], horizontal=True)
    mode = "api" if mode_label == "API" else "mock"
    review_id = hashlib.sha256((source_id + text + mode).encode()).hexdigest()
    if st.session_state.get("review_id") != review_id:
        st.session_state.review_id = review_id
        st.session_state.reviewed = False
        st.session_state.pop("summary", None)

    left, right = st.columns(2)
    with left:
        st.text_area("Văn bản gốc", st.session_state.source_text, height=360, disabled=True)
    with right:
        st.text_area("Văn bản sẽ dùng để tóm tắt", text, height=360, disabled=True)
    st.caption(f"Đã thay {len(mapping)} giá trị khác nhau. Giao diện chưa sử dụng NER.")
    st.download_button("Tải văn bản đã ẩn", text, file_name="anonymized.txt", mime="text/plain")
    with st.expander("Mapping khôi phục — chứa dữ liệu gốc nhạy cảm"):
        st.caption("Chỉ lưu ở nơi bạn kiểm soát. Mapping không được gửi tới API.")
        st.download_button("Tải mapping", json.dumps(mapping, ensure_ascii=False, indent=2),
                           file_name="mapping.json", mime="application/json")

    if mode == "api":
        st.info("API dùng cấu hình trong .env. Khi bấm tóm tắt, bản văn đã ẩn sẽ được gửi tới nhà cung cấp.")
        st.checkbox("Tôi đã duyệt bản đã ẩn và đồng ý gửi bản này tới API", key="reviewed")
    if st.button("Tóm tắt", type="primary", disabled=mode == "api" and not st.session_state.reviewed):
        st.session_state.pop("summary", None)
        try:
            with st.spinner("Đang tóm tắt..."):
                st.session_state.summary = summarize(text, mode=mode)
        except (OSError, ValueError, RuntimeError) as exc:
            st.error(str(exc))
    if "summary" in st.session_state:
        st.subheader("Kết quả")
        # Display untrusted output without loading Markdown images or links.
        st.text(st.session_state.summary)
        st.download_button("Tải báo cáo", st.session_state.summary,
                           file_name="summary.md", mime="text/markdown")


if __name__ == "__main__":
    main()
