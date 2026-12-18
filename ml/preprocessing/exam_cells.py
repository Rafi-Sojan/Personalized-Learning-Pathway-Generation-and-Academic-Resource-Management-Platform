"""Recover printed table rows and retain the original visual evidence for review."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import replace
from threading import Lock
import re
from typing import Any

from ml.preprocessing.exam_quality import review_rows
from ml.preprocessing.question_parser import ParsedQuestion, _has_solution_page_heading

# PyMuPDF table discovery shares module-level state across pages.
_TABLE_LOCK = Lock()
_SECTION = re.compile(
    r"\b(?:part\s*[-:–—]?\s*([ab])\b|(?:(?:improvement\s+)?(quiz|test))(?:\s*[-–:]?\s*(?:i{1,3}|[123]))?\s*$)",
    re.I,
)
_KEY = re.compile(
    r"\b(?:scheme\s*(?:&|and|of)\s*solutions?|solutions?\s+with\s+scheme|long scheme|short scheme|answer key|solutions? with marks|rubrics\s+points|scheme of evaluation)\b|(?:cie|test)\s*[-–]?\s*(?:i{1,3}|[123])\s*(?:\(improvement\s*\))?\s*:\s*scheme\b",
    re.I,
)
_LABEL = re.compile(r"(\d{1,2}(?:\.\d{1,2})?)?([a-h])?")
_PAPER = re.compile(
    r"\b(?:cie|test|quiz)\s*[-–:]?\s*(?:i{1,3}|[123])\b|improvement (?:cie|test|quiz)",
    re.I,
)


def _text(v: str | None) -> str:
    """Flatten cell wrapping only after column boundaries have been established."""
    return " ".join((v or "").split())


def has_inline_key(text: str) -> bool:
    """Detect repeated worked answers and point-by-point marking rubrics in a text layer."""
    return len(re.findall(r"\bans(?:wer)?\s*:\s*[^\s_.]", text, re.I)) >= 2 or bool(
        re.search(
            r"\bany\s*[-–:]\s*\d+\s*\+\s*(?:explanation|diagram|example)\b", text, re.I
        )
    )


def is_answer_sheet(text: str, *, embedded: bool = True) -> bool:
    """Recognize a solution masthead before a question table, including split headers."""
    head = _text(text)[:850]
    answer = _KEY.search(head)
    return (
        (embedded and has_inline_key(text))
        or _has_solution_page_heading(text)
        or bool(
            answer
            and answer.start() < 400
            and not re.search(
                r"\b(?:PART\s*[-–]?\s*[AB]|Q\.?\s*Nos?\.?)\b",
                head[: answer.start()],
                re.I,
            )
        )
    )


def _section(
    text: str, previous: tuple[str | None, bool], part_a: bool
) -> tuple[str | None, bool]:
    """Prefer printed headings over a default assigned to Part A."""
    match = _SECTION.search(text)
    if not match:
        return previous
    part = match[1].upper() if match[1] else None
    return part, bool(
        re.search(r"\bquiz\b", text, re.I)
        or (part == "A" and part_a and not re.search(r"\btest\b", text, re.I))
    )


def _table_rows(
    table: Any,
    number: int,
    section: tuple[str | None, bool],
    part_a: bool,
    assessment: str | None,
) -> tuple[list[ParsedQuestion], tuple[str | None, bool]]:
    """Accept a complete ruled M/BT/CO table, or leave the fallback parser in control."""
    result: list[ParsedQuestion] = []
    last = None
    for layout, raw in zip(table.rows, table.extract()):
        cells = [_text(v) for v in raw]
        label, body, mark = "".join(cells[:-4]), cells[-4], cells[-3]
        if re.search(r"\bM\s+BT\s+CO\b", label, re.I) and not mark:
            section = _section(label, section, part_a)
            continue
        if not re.fullmatch(r"0?[1-9]|1\d|20", mark):
            if re.fullmatch(r"m(?:arks?)?\.?", mark, re.I) or not mark and not label:
                section = _section(body, section, part_a)
                continue
            if " ".join(cells).strip().upper() == "OR":
                continue
            return [], section
        if not all(
            re.fullmatch(r"(?:CO|L)?0?[1-6](?:\s*,\s*0?[1-6])*", v, re.I)
            for v in cells[-2:]
        ):
            return [], section
        m = _LABEL.fullmatch(re.sub(r"\s+|[()]|\.(?!\d)", "", label.lower()))
        if not m or not (m[1] or m[2] and last) or len(body) < 4 or len(body) > 20000:
            return [], section
        if _KEY.search(body) or re.search(
            r"\b(?:ans(?:wer)?|solution)\s*:", body, re.I
        ):
            return [], section
        last = m[1] or last
        box = layout.cells[-4]
        if not box:
            return [], section
        result.append(
            ParsedQuestion(
                body,
                section[0],
                "quiz" if section[1] else "main",
                question_number=last,
                subpart=m[2],
                marks=float(mark),
                source_page=number,
                assessment_type=assessment,
                source_box=tuple(box),
            )
        )
    return result, section


def reconcile_cells(
    data: bytes,
    candidates: list[ParsedQuestion],
    *,
    part_a_is_quiz: bool,
    max_chars: int,
    ocr_pages: Mapping[int, str] | None = None,
) -> list[ParsedQuestion]:
    """Read original geometry where available. Never use an answer table as a question source."""
    import fitz

    by_page: dict[int, list[ParsedQuestion]] = defaultdict(list)
    for q in candidates:
        by_page[q.source_page or 0].append(q)
    section: tuple[str | None, bool] = (None, False)
    assessment = None
    in_key = False
    next_section = None
    with fitz.open(stream=data, filetype="pdf") as document:
        for number, page in enumerate(document, 1):
            previous = by_page[number]
            if next_section:
                section = next_section
                next_section = None
            if page.rotation or page.rect.is_empty:
                continue
            text = (ocr_pages or {}).get(number) or page.get_text(sort=True)
            head = _text(text)[:850]
            if not head and not in_key:
                continue
            title = _PAPER.search(head[:330])
            # A numbered quiz inside the same marking scheme is a section,
            # not a new paper. A fresh course masthead can still reset the state.
            if (
                in_key
                and number not in (ocr_pages or {})
                and title
                and re.search(
                    r"\bpart\s*[-–:]?\s*[AB]\s*[-–:]?\s*$", head[: title.start()], re.I
                )
            ):
                title = None
            semester = re.search(
                r"\b(?:end semester|semester end|examinations?)\b", head[:330], re.I
            )
            if (
                title
                or semester
                or re.search(
                    r"\b(?:course code|maximum marks|question paper)\b",
                    head[:350],
                    re.I,
                )
            ):
                in_key = False
            if re.search(
                r"(?im)^\s*(?:answer|ansewr)\s*:\s*\S", text
            ) and not re.search(r"\b(?:part\s*[-–]?\s*[ab]|BT\s+CO)\b", head, re.I):
                in_key = True
            if (
                len(
                    re.findall(
                        r"\b(?:definition|example|diagram|explanation|difference|program|calculation|steps?)s?\s*(?:of [^.;]{1,25})?\s*[-–:]\s*\d+(?:[.,]\d+)?\s*(?:m\b|marks?\b|\*)",
                        text,
                        re.I,
                    )
                )
                >= 2
            ):
                in_key = True
            if in_key:
                by_page[number] = []
                continue
            if len(head) < 35:
                continue
            if is_answer_sheet(text, embedded=number not in (ocr_pages or {})):
                by_page[number] = []
                section = (None, False)
                assessment = None
                in_key = True
                continue
            if title:
                assessment = "test"
                section = (None, "quiz" in title.group().lower())
                if section[1] and not re.search(
                    r"\b(?:part\s*[-–]?\s*b|test)\b", head, re.I
                ):
                    by_page[number] = [
                        replace(q, question_kind="quiz") for q in previous
                    ]
            elif semester:
                assessment = "see"
                section = (None, False)
            elif previous and previous[0].assessment_type:
                assessment = previous[0].assessment_type
            parts = list(
                re.finditer(
                    r"(?im)^\s*(?:Q\.?\s*No\.?\s+)?PART\s*[-–:]?\s*([AB])\b", text
                )
            )
            if parts:
                next_section = _section(parts[-1][0], section, part_a_is_quiz)
            if (
                re.search(r"\bQ\.?\s*No\.?\s+Quiz\s+M\b(?!\s+BT)", head, re.I)
                and len(text) > 1800
                and re.search(
                    r"\b(?:refers to|is defined as|these (?:are|packages)|for example)\b",
                    text,
                    re.I,
                )
            ):
                # Short-mark question/answer sheets lack the BT and CO columns.
                by_page[number] = []
                in_key = True
                continue
            # Text-only pages and raster scans have no vector table boundaries.
            paths = page.get_drawings()
            if not 4 <= len(paths) <= 1800:
                continue
            found: list[ParsedQuestion] = []
            incomplete = False
            try:
                with _TABLE_LOCK:
                    tables = page.find_tables(strategy="lines_strict").tables
            except (
                ValueError,
                RuntimeError,
                IndexError,
                KeyError,
                ArithmeticError,
                TypeError,
            ):
                continue
            for table in sorted(
                tables,
                key=lambda t: t.bbox[1],
            ):
                if (
                    table.col_count not in (5, 6)
                    or table.row_count < 2
                    or table.bbox[2] - table.bbox[0] < page.rect.width * 0.55
                ):
                    continue
                top = table.bbox[1]
                above = page.get_text(
                    clip=fitz.Rect(0, 0, page.rect.width, top), sort=True
                )
                if _KEY.search(_text(above)):
                    break
                if above.strip():
                    section = _section(
                        _text(above.strip().splitlines()[-1]), section, part_a_is_quiz
                    )
                rows, section = _table_rows(
                    table, number, section, part_a_is_quiz, assessment
                )
                if rows:
                    found.extend(rows)
                elif table.row_count >= 3 and re.search(
                    r"\b(?:BTL?|CO|PART\s*[-–]?\s*[AB])\b",
                    _text(page.get_text(clip=table.bbox)),
                    re.I,
                ):
                    incomplete = True
            if not found or incomplete:
                continue
            # A stray embedded table must not overwrite another section of the paper.
            if len(found) < 2 or sum(len(q.prompt) for q in found) > max_chars:
                continue
            by_page[number] = review_rows(found)
    ordered = [q for n in sorted(by_page) for q in by_page[n]]
    return (
        ordered[:1000]
        if sum(len(q.prompt) for q in ordered) <= max_chars
        else candidates
    )
