"""Plain-text extraction; scanned PDFs require an external OCR step."""

from pathlib import Path


def extract_text(path: str | Path) -> str:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")
    if path.suffix.lower() == ".docx":
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        def blocks(container):
            for block in container.iter_inner_content():
                if isinstance(block, Paragraph):
                    yield block.text
                elif isinstance(block, Table):
                    for row in block.rows:
                        for cell in row.cells:
                            yield from blocks(cell)

        document = Document(path)
        parts = list(blocks(document))
        for section in document.sections:
            for area in (section.header, section.first_page_header,
                         section.even_page_header, section.footer,
                         section.first_page_footer, section.even_page_footer):
                parts.extend(blocks(area))
        text = "\n".join(parts)
    elif path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are unsupported; decrypt locally first.")
        pages = [page.extract_text() or "" for page in reader.pages]
        if any(not page.strip() for page in pages):
            raise ValueError("A PDF page has no extractable text; run OCR first.")
        text = "\n\n".join(pages)
    else:
        raise ValueError("Unsupported document format. Use .pdf or .docx.")
    if not text.strip():
        raise ValueError("No text found in the document.")
    return text.strip()
