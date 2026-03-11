import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Literal


@dataclass
class ExtractedTextResult:
    text: str
    source_format: str
    parse_status: Literal["ok", "partial", "failed"]
    warnings: List[str] = field(default_factory=list)


def _extract_pdf_text(file_bytes: bytes) -> ExtractedTextResult:
    warnings: List[str] = []
    extracted_text = ""

    try:
        import pdfplumber  # type: ignore

        pages: List[str] = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                page_text = (page.extract_text() or "").strip()
                if page_text:
                    pages.append(page_text)
        extracted_text = "\n\n".join(pages).strip()
    except Exception as exc:
        warnings.append(f"pdfplumber failed: {exc.__class__.__name__}")

    if not extracted_text:
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(io.BytesIO(file_bytes))
            pages = []
            for page in reader.pages:
                page_text = (page.extract_text() or "").strip()
                if page_text:
                    pages.append(page_text)
            extracted_text = "\n\n".join(pages).strip()
        except Exception as exc:
            warnings.append(f"pypdf failed: {exc.__class__.__name__}")

    if extracted_text:
        status: Literal["ok", "partial", "failed"] = "partial" if warnings else "ok"
        return ExtractedTextResult(
            text=extracted_text,
            source_format="pdf",
            parse_status=status,
            warnings=warnings,
        )

    warnings.append("No text extracted from PDF (possibly scanned or image-based).")
    return ExtractedTextResult(
        text="",
        source_format="pdf",
        parse_status="failed",
        warnings=warnings,
    )


def _extract_docx_text(file_bytes: bytes) -> ExtractedTextResult:
    warnings: List[str] = []
    text_parts: List[str] = []
    try:
        from docx import Document  # type: ignore

        document = Document(io.BytesIO(file_bytes))
        for paragraph in document.paragraphs:
            value = paragraph.text.strip()
            if value:
                text_parts.append(value)
        for table in document.tables:
            for row in table.rows:
                row_values = []
                for cell in row.cells:
                    value = cell.text.strip()
                    if value:
                        row_values.append(value)
                if row_values:
                    text_parts.append(" | ".join(row_values))
    except Exception as exc:
        warnings.append(f"python-docx failed: {exc.__class__.__name__}")
        return ExtractedTextResult(
            text="",
            source_format="docx",
            parse_status="failed",
            warnings=warnings,
        )

    text = "\n".join(text_parts).strip()
    if not text:
        warnings.append("No text extracted from DOCX.")
        return ExtractedTextResult(
            text="",
            source_format="docx",
            parse_status="failed",
            warnings=warnings,
        )

    return ExtractedTextResult(
        text=text,
        source_format="docx",
        parse_status="ok",
        warnings=warnings,
    )


def _extract_plain_text(file_bytes: bytes, source_format: str) -> ExtractedTextResult:
    text = file_bytes.decode("utf-8", errors="ignore").strip()
    status: Literal["ok", "partial", "failed"] = "ok" if text else "failed"
    warnings: List[str] = [] if text else ["Input text file is empty."]
    return ExtractedTextResult(
        text=text,
        source_format=source_format,
        parse_status=status,
        warnings=warnings,
    )


def extract_text_from_file(file_bytes: bytes, file_name: str) -> ExtractedTextResult:
    ext = Path(file_name).suffix.lower()
    if ext == ".pdf":
        return _extract_pdf_text(file_bytes)
    if ext == ".docx":
        return _extract_docx_text(file_bytes)
    if ext in {".txt", ".md", ".rtf"}:
        return _extract_plain_text(file_bytes, ext.lstrip("."))

    result = _extract_plain_text(file_bytes, "unknown")
    result.parse_status = "partial" if result.text else "failed"
    result.warnings.append(f"Unsupported extension '{ext or 'none'}', used utf-8 fallback.")
    return result
