"""Select a bounded layout fallback for question papers with detached labels."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO

from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from ml.preprocessing.question_parser import ParsedQuestion, parse_question_records


_DETACHED_LABEL = re.compile(
    r"^[ \t]*(?:\d{1,3}\.\d{1,3}|\d{1,3}[ \t]*[a-h][.)]?|\d{1,3}\([a-h]\)|[a-h])[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_PAGE_MARKER = re.compile(r"^\[\[PAGE \d+\]\]$", re.MULTILINE)
_SOURCE_PAGE_MARKER = re.compile(r"\[\[PAGE\s+(\d+)\]\]", re.IGNORECASE)


@dataclass(frozen=True)
class QuestionPaperExtraction:
    """Carry the selected parser input, candidate rows, and extraction mode."""

    text: str
    questions: list[ParsedQuestion]
    mode: str


def question_paper_has_text(text: str) -> bool:
    """Check for actual text content since page markers alone can exceed the OCR threshold."""
    return len(_PAGE_MARKER.sub("", text).strip()) >= 20


def mark_exam_page(number: int, body: str) -> str:
    """Serialize a physical PDF page without interpreting marker-like source text as coordinates."""
    return f"[[PAGE {number}]]\n" + _SOURCE_PAGE_MARKER.sub(r"[PAGE \1]", body)


def exam_pdf_page_identity(data: bytes) -> str | None:
    """Fingerprint serialized PDF pages, including their graphics, without document metadata."""
    try:
        reader = PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted or not reader.pages:
            return None
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        output = BytesIO()
        writer.write(output)
    except (PdfReadError, OSError, ValueError, TypeError, KeyError, RecursionError):
        # The raw checksum still protects papers that the PDF writer cannot copy.
        return None
    return sha256(output.getbuffer()).hexdigest()


def extract_layout_text(
    pages: Sequence[PageObject], max_chars: int, *, ocr_pages: Mapping[int, str] | None = None,
) -> str:
    """Use positional digital text and reuse OCR output at its original page index."""
    total = 0
    chunks: list[str] = []
    ocr_pages = ocr_pages or {}
    for number, page in enumerate(pages, 1):
        body = ocr_pages.get(number)
        if body is None:
            body = page.extract_text(extraction_mode="layout", layout_mode_space_vertically=False) or ""
        chunk = mark_exam_page(number, body)
        total += len(chunk) + bool(chunks)
        if total > max_chars:
            raise ValueError("Layout text exceeds the configured extraction limit")
        chunks.append(chunk)
    return "\n".join(chunks)


def _labeled_rows_by_page(
    questions: Sequence[ParsedQuestion],
) -> dict[int, set[tuple[str | None, str, str | None, str | None]]]:
    """Group distinct printed question identities by their recorded PDF start pages."""
    labels: dict[int, set[tuple[str | None, str, str | None, str | None]]] = defaultdict(set)
    for question in questions:
        if question.source_page is not None and question.question_number is not None:
            labels[question.source_page].add(
                (question.paper_part, question.question_number, question.subpart, question.assessment_type)
            )
    return labels


def select_question_paper_extraction(
    pages: Sequence[PageObject], plain_text: str, *, max_chars: int, part_a_is_quiz: bool,
    ocr_pages: Mapping[int, str] | None = None,
) -> QuestionPaperExtraction:
    """Use positional extraction for detached digital labels while preserving scanned page text."""
    ocr_pages = ocr_pages or {}
    plain = parse_question_records(plain_text, part_a_is_quiz=part_a_is_quiz)
    plain_mode = "plain"
    if ocr_pages:
        plain_mode = "ocr" if len(ocr_pages) == len(pages) else "mixed_ocr"
    original = QuestionPaperExtraction(plain_text, plain, plain_mode)
    detached_pages = {
        number
        for number, page in enumerate(_PAGE_MARKER.split(plain_text))
        if number not in ocr_pages and len(_DETACHED_LABEL.findall(page)) >= 4
    }
    if not detached_pages:
        return original

    try:
        layout_text = extract_layout_text(pages, max_chars, ocr_pages=ocr_pages)
    except (PdfReadError, ValueError, ArithmeticError, NotImplementedError):
        return original
    layout = parse_question_records(
        layout_text, part_a_is_quiz=part_a_is_quiz, table_layout=True, plain_pages=ocr_pages.keys(),
    )
    layout_pages = _labeled_rows_by_page(layout)
    plain_pages = _labeled_rows_by_page(plain)
    layout_count = sum(map(len, layout_pages.values()))
    plain_count = sum(map(len, plain_pages.values()))
    # Protect coverage everywhere and keep fully classified plain labels on pages
    # without a detachment signal, where the alternate text has less justification.
    if (
        len(layout) != layout_count or layout_count - plain_count < max(3, (plain_count + 4) // 5)
    ):
        return original
    for page, labels in plain_pages.items():
        alternate = layout_pages.get(page, set())
        if len(alternate) < len(labels):
            return original
        if page not in detached_pages and any(label[0] and label[3] and label not in alternate for label in labels):
            return original
    return QuestionPaperExtraction(layout_text, layout, "mixed_layout_ocr" if ocr_pages else "layout")
