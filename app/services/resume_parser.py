"""Resume PDF/DOCX text extraction service."""

from __future__ import annotations

import re
from pathlib import Path


def _clean_text(raw: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.splitlines()]
    non_empty = [line for line in lines if line]
    return "\n".join(non_empty)


def extract_resume_text(file_path: str | Path) -> str:
    """Extract clean plain text from an uploaded PDF or DOCX file."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Resume file not found: {path}")

    ext = path.suffix.lower().lstrip(".")
    if ext == "pdf":
        text = _extract_pdf_text(path)
    elif ext == "docx":
        text = _extract_docx_text(path)
    else:
        raise ValueError(f"Unsupported resume file extension: .{ext}")

    cleaned = _clean_text(text)
    if len(cleaned) < 25:
        raise ValueError(
            "Could not extract readable text from this resume. "
            "Please upload a text-based PDF or DOCX (not a scanned image)."
        )
    return cleaned


def _extract_pdf_text(path: Path) -> str:
    from pypdf import PdfReader

    try:
        reader = PdfReader(str(path))
    except Exception as exc:
        raise ValueError(f"Invalid or corrupted PDF file: {exc}") from exc

    chunks: list[str] = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        if page_text.strip():
            chunks.append(page_text)
    return "\n".join(chunks)


def _extract_docx_text(path: Path) -> str:
    from docx import Document

    try:
        doc = Document(str(path))
    except Exception as exc:
        raise ValueError(f"Invalid or corrupted DOCX file: {exc}") from exc

    chunks: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                chunks.append(" | ".join(cells))
    return "\n".join(chunks)
