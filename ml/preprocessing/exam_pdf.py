"""Select a bounded layout fallback for question papers with detached labels."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO

from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.errors import PdfReadError
from pypdf.generic import ArrayObject, DictionaryObject, StreamObject

from ml.preprocessing.question_parser import ParsedQuestion, _has_solution_page_heading, parse_question_records


_DETACHED_LABEL = re.compile(
    r"^[ \t]*(?:\d{1,3}\.\d{1,3}|\d{1,3}[ \t]*[a-h][.)]?|\d{1,3}\([a-h]\)|[a-h])[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)
_PAGE_MARKER = re.compile(r"^\[\[PAGE \d+\]\]$", re.MULTILINE)
_SOURCE_PAGE_MARKER = re.compile(r"\[\[PAGE\s+(\d+)\]\]", re.IGNORECASE)
_TABLE_PART = re.compile(r"\bpart\s*[-:–—\x13]?\s*([AB])\b", re.IGNORECASE)
_TABLE_MARKS_HEADER = re.compile(r"\b(?:m|marks)\s+bt\s+co\b", re.IGNORECASE)
_PRINTED_OPTION = re.compile(r"^\s*OR\s*$", re.I | re.MULTILINE)
_OPTION_LABEL = re.compile(
    r"^[ \t]{0,10}([1-9]\d{0,2})(?:[a-h][.)]?[ \t]{2,}|[ \t]{2,}(?=[a-h][ \t]{2,}|[A-Z]))",
    re.MULTILINE,
)
_PROMPT_OPENING = re.compile(r"^(?:what|which|why|how|define|explain|describe|compute|calculate|prove|solve|find|design|draw|list|state|show)\b", re.I)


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


def has_hidden_scan_text(page: PageObject) -> bool:
    """Recognize an image page whose direct text operators all use invisible rendering."""
    try:
        content = page.get_contents()
        resources = page["/Resources"]
        if content is None or not isinstance(resources, DictionaryObject):
            return False
        objects = resources["/XObject"]
        if not isinstance(objects, DictionaryObject):
            return False
        render_mode = 0
        saved_modes: list[int] = []
        found_text = False
        found_image = False
        for args, command in content.operations:
            if command == b"q":
                saved_modes.append(render_mode)
            elif command == b"Q":
                if not saved_modes:
                    return False
                render_mode = saved_modes.pop()
            elif command == b"Tr":
                render_mode = int(args[0])
            elif command == b"Do":
                drawn_object = objects[args[0]]
                if not isinstance(drawn_object, DictionaryObject) or drawn_object.get("/Subtype") != "/Image":
                    return False
                found_image = True
            elif command in {b"Tj", b"TJ", b"'", b'"'}:
                if render_mode != 3:
                    return False
                found_text = True
        return found_image and found_text
    except (PdfReadError, AttributeError, IndexError, KeyError, TypeError, ValueError, OSError, NotImplementedError):
        return False


def exact_scan_page_identity(page: PageObject) -> str | None:
    """Fingerprint a single visible scan and the simple PDF operations that display it."""
    try:
        content = page.get_contents()
        resources = page["/Resources"]
        if content is None or page.get("/Annots") or not isinstance(resources, DictionaryObject):
            return None
        operations = content.operations
        pictures = [args[0] for args, command in operations if command == b"Do"]
        if len(pictures) != 1 or any(
            command not in {b"q", b"Q", b"cm", b"RG", b"rg", b"gs", b"re", b"f", b"W", b"W*", b"n", b"Do"}
            for _, command in operations
        ):
            return None
        objects = resources["/XObject"]
        if not isinstance(objects, DictionaryObject):
            return None
        image = objects[pictures[0]]
        if (not isinstance(image, StreamObject) or image.get("/Subtype") != "/Image"
                or image.get("/Filter") != "/DCTDecode" or any(key in image for key in ("/Mask", "/SMask", "/ImageMask"))):
            return None
        space = image["/ColorSpace"]
        color_signature: tuple[str, ...]
        if isinstance(space, ArrayObject) and len(space) == 2 and space[0] == "/ICCBased":
            profile = space[1].get_object()
            if not isinstance(profile, StreamObject):
                return None
            color_signature = (str(profile.get("/N")), str(profile.get("/Alternate")), sha256(profile.get_data()).hexdigest())
        elif space in ("/DeviceGray", "/DeviceRGB", "/DeviceCMYK"):
            color_signature = (str(space),)
        else:
            return None
        graphics = []
        for args, command in operations:
            if command != b"gs":
                continue
            states = resources["/ExtGState"]
            state = states[args[0]] if isinstance(states, DictionaryObject) else None
            if not isinstance(state, DictionaryObject) or not set(state) <= {"/ca", "/CA", "/BM"}:
                return None
            graphics.append(sorted((str(key), str(value)) for key, value in state.items()))
        parameters = tuple(str(image.get(key)) for key in (
            "/Width", "/Height", "/BitsPerComponent", "/ColorTransform", "/Decode", "/DecodeParms", "/Interpolate", "/Intent",
        ))
        page_shape = (tuple(page.mediabox), tuple(page.cropbox), page.rotation, page.get("/UserUnit", 1))
        signature = (page_shape, operations, graphics, color_signature, parameters, sha256(image.get_data()).hexdigest())
        return sha256(repr(signature).encode()).hexdigest()
    except (PdfReadError, AttributeError, IndexError, KeyError, TypeError, ValueError, OSError, NotImplementedError):
        return None


def needs_photographed_table_recovery(pages: Sequence[PageObject], questions: Sequence[ParsedQuestion]) -> bool:
    """Identify unreliable numbering on a one-page photographed, two-part marks table."""
    if len(pages) != 1 or not isinstance(pages[0], PageObject):
        return False
    try:
        page = pages[0]
        if not len(page.images):
            return False
        layout = page.extract_text(extraction_mode="layout", layout_mode_space_vertically=False) or ""
    except (PdfReadError, ValueError, ArithmeticError, NotImplementedError):
        return False
    if _has_solution_page_heading(layout):
        return False
    if not _TABLE_MARKS_HEADER.search(layout) or {match.upper() for match in _TABLE_PART.findall(layout)} != {"A", "B"}:
        return False
    keys = {(row.paper_part, row.question_number, row.subpart) for row in questions}
    return len(keys) != len(questions) or {row.paper_part for row in questions} != {"A", "B"} or any(not row.question_number for row in questions)


def can_retry_empty_scanned_paper(pages: Sequence[PageObject], extraction: QuestionPaperExtraction) -> bool:
    """Allow coordinate OCR on short scans whose whole-page extraction yielded no questions."""
    if extraction.questions or not 1 <= len(pages) <= 4:
        return False
    first_body = _PAGE_MARKER.split(extraction.text)[1:2]
    if first_body and _has_solution_page_heading(first_body[0]):
        return False
    try:
        return all(isinstance(page, PageObject) for page in pages) and any(len(page.images) for page in pages)
    except (PdfReadError, ValueError, ArithmeticError, NotImplementedError):
        return False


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


def _printed_location(row: ParsedQuestion) -> tuple[str | None, str | None, str | None, str | None]:
    """Use the printed identity key within one physical source page."""
    return row.paper_part, row.question_number, row.subpart, row.assessment_type


def _has_unanchored_options(body: str, rows: set[str]) -> bool:
    """Keep OR pages separate unless each alternative has a distinct retained printed number."""
    sections = _PRINTED_OPTION.split(body)
    for before, after in zip(sections, sections[1:]):
        previous = _OPTION_LABEL.findall(before)
        following = _OPTION_LABEL.match(after.lstrip("\r\n"))
        if (not previous or following is None or following[1] == previous[-1]
                or not {previous[-1], following[1]} <= rows):
            return True
    return False


def _reconcile_layout_pages(
    original: list[ParsedQuestion], alternate: list[ParsedQuestion], conflict_pages: set[int], detached_pages: set[int],
) -> list[ParsedQuestion]:
    """Recover clear layout pages independently of unrelated defects elsewhere in the packet."""
    candidates = conflict_pages | detached_pages
    by_page: dict[int, list[ParsedQuestion]] = defaultdict(list)
    replacements: dict[int, list[ParsedQuestion]] = defaultdict(list)
    for row in original:
        by_page[row.source_page or 0].append(row)
    for row in alternate:
        if row.source_page is not None and row.source_page in candidates:
            replacements[row.source_page].append(row)
    for page in list(replacements):
        previous, proposed = by_page[page], replacements[page]
        old_keys = Counter(_printed_location(row) for row in previous if row.question_number)
        new_keys = Counter(_printed_location(row) for row in proposed if row.question_number)
        old_conflicts = sum(count - 1 for count in old_keys.values())
        new_conflicts = sum(count - 1 for count in new_keys.values())
        new_rows = {_printed_location(row): row for row in proposed if row.question_number}
        clean_rows = [row for row in previous if row.question_number and old_keys[_printed_location(row)] == 1]
        resolves_conflicts = page in conflict_pages and new_conflicts < old_conflicts
        recovers_labels = (page in detached_pages and new_conflicts == old_conflicts == 0
                           and len(new_keys) - len(old_keys) >= max(2, (len(old_keys) + 4) // 5))
        if (not (resolves_conflicts or recovers_labels) or len(new_keys) < len(old_keys)
                or any(not row.question_number for row in proposed)
                or any(_printed_location(row) not in new_rows for row in clean_rows)):
            del replacements[page]
            continue
        if any((row.marks is not None and new_rows[_printed_location(row)].marks is None)
               or len(new_rows[_printed_location(row)].prompt) * 2 < len(row.prompt) for row in clean_rows):
            del replacements[page]
            continue
        # The layout can move a mislabelled row to its genuine printed number.
        # Keep the original when distinct plausible prompts disappear entirely.
        proposed_words = [set(re.findall(r"[^\W\d_]+", row.prompt.casefold())) for row in proposed]
        for row in previous:
            if old_keys[_printed_location(row)] < 2 or (row.marks is None and not _PROMPT_OPENING.match(row.prompt)):
                continue
            prior_words = set(re.findall(r"[^\W\d_]+", row.prompt.casefold()))
            if len(prior_words) >= 4 and not any(len(prior_words & words) * 3 >= len(prior_words) * 2
                                                  for words in proposed_words):
                del replacements[page]
                break
    if not replacements:
        return original
    return [row for page in sorted(by_page.keys() | replacements.keys())
            for row in (replacements[page] if page in replacements else by_page[page])]


def select_question_paper_extraction(
    pages: Sequence[PageObject], plain_text: str, *, max_chars: int, part_a_is_quiz: bool,
    ocr_pages: Mapping[int,str] | None = None, pdf_data: bytes | None = None,
) -> QuestionPaperExtraction:
    """Combine the bounded text pass with ruled source cells when PDF bytes are available."""
    result = _select_text(pages, plain_text, max_chars=max_chars, part_a_is_quiz=part_a_is_quiz, ocr_pages=ocr_pages)
    if pdf_data is None:
        return result
    from ml.preprocessing.exam_cells import reconcile_cells

    try:
        rows = reconcile_cells(pdf_data, result.questions, part_a_is_quiz=part_a_is_quiz, max_chars=max_chars, ocr_pages=ocr_pages)
    except (ImportError, RuntimeError, ValueError, IndexError, KeyError, ArithmeticError, TypeError):
        return result
    if rows == result.questions:
        return result
    return QuestionPaperExtraction(result.text, rows, "mixed_cells_ocr" if ocr_pages else "cells")


def _select_text(
    pages: Sequence[PageObject], plain_text: str, *, max_chars: int, part_a_is_quiz: bool,
    ocr_pages: Mapping[int, str] | None = None,
) -> QuestionPaperExtraction:
    """Use positional extraction for detached digital labels while preserving scanned page text."""
    ocr_pages = ocr_pages or {}
    plain = parse_question_records(plain_text, part_a_is_quiz=part_a_is_quiz, plain_pages=ocr_pages.keys())
    plain_mode = "plain"
    if ocr_pages:
        plain_mode = "ocr" if len(ocr_pages) == len(pages) else "mixed_ocr"
    original = QuestionPaperExtraction(plain_text, plain, plain_mode)
    detached_pages = {
        number
        for number, page in enumerate(_PAGE_MARKER.split(plain_text))
        if number not in ocr_pages and len(_DETACHED_LABEL.findall(page)) >= 4
    }
    source_keys = Counter((row.source_page, _printed_location(row)) for row in plain if row.question_number)
    conflicting_pages = {page for (page, _), count in source_keys.items()
                         if page is not None and page not in ocr_pages and count > 1}
    if not detached_pages and not conflicting_pages:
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
    option_pages = {
        number for number, body in enumerate(_PAGE_MARKER.split(layout_text))
        if number in conflicting_pages and _has_unanchored_options(body, {key[1] for key in layout_pages.get(number, set())})
    }
    reconciled = _reconcile_layout_pages(plain, layout, conflicting_pages - option_pages, detached_pages)
    mode = "mixed_layout_ocr" if ocr_pages else "layout_reconciled"
    conservative = QuestionPaperExtraction(plain_text, reconciled, mode) if reconciled != plain else original
    if not detached_pages:
        return conservative
    layout_count = sum(map(len, layout_pages.values()))
    plain_count = sum(map(len, plain_pages.values()))
    # Protect coverage everywhere and keep fully classified plain labels on pages
    # without a detachment signal, where the alternate text has less justification.
    if (
        len(layout) != layout_count or layout_count - plain_count < max(3, (plain_count + 4) // 5)
    ):
        return conservative
    for page, labels in plain_pages.items():
        alternate = layout_pages.get(page, set())
        if len(alternate) < len(labels):
            return conservative
        if page not in detached_pages and any(label[0] and label[3] and label not in alternate for label in labels):
            return conservative
    return QuestionPaperExtraction(layout_text, layout, "mixed_layout_ocr" if ocr_pages else "layout")
