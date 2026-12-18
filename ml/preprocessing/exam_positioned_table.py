"""Read numbered rows in photographed exam tables using word coordinates."""

from __future__ import annotations

import re
from dataclasses import dataclass
from statistics import median
from time import monotonic
from typing import TYPE_CHECKING

from ml.preprocessing.question_parser import ParsedQuestion

if TYPE_CHECKING:
    from PIL.Image import Image


_LABEL = re.compile(r"^(?:(?P<decimal>[1-9]\d?\.\d{1,2})|(?P<number>[1-9]\d?)(?:\(?(?P<subpart>[a-h])\)?)?|(?P<continuation>[a-h]))$", re.I)
_CIE_TITLE = re.compile(r"\b(?:CIE|TEST|QUIZ)\s*[-–—:\x13]?\s*(?:I{1,3}|[1-3])\b|\bIMPROVEMENT\s+(?:CIE|TEST)\b", re.I)
_SEE_TITLE = re.compile(r"\b(?:semester\s+end|B\.?\s*E\.?\s+(?:regular\s+)?examinations?)\b", re.I)
_SOLUTION = re.compile(r"\b(?:scheme\s*(?:and|&)\s*solutions?|model\s+answers?|answer\s+key)\b", re.I)
_STOP = re.compile(r"^\W*(?:course\s+outcomes?|marks?\s+distribution|(?:[BM]T\W{0,3})?blooms?\s+taxonomy|question\s+paper\s+pattern)\b", re.I)


@dataclass(frozen=True)
class Word:
    """Carry one printed or recognized word with coordinates in the page raster."""

    text: str
    x: float
    y: float
    height: float


@dataclass(frozen=True)
class _Header:
    """Describe a repeated label and marks header in visual page order."""

    y: float
    number: float
    marks: float
    separation: float
    height: float


def _plain(word: Word) -> str:
    """Normalize an isolated table header for landmark recognition."""
    return re.sub(r"[^a-z0-9]", "", word.text.casefold())


def _visual_lines(words: list[Word]) -> list[list[Word]]:
    """Group positioned words in display order regardless of PDF stream order."""
    lines: list[list[Word]] = []
    for word in sorted(words, key=lambda item: item.y):
        if not lines or word.y - lines[-1][0].y > max(4, .55 * word.height):
            lines.append([])
        lines[-1].append(word)
    return [sorted(line, key=lambda word: word.x) for line in lines]


def _headers(words: list[Word], width: int) -> list[_Header]:
    """Use the narrow M, BT, CO columns and left question-number header to establish the table rails."""
    candidates: list[tuple[Word, Word, Word | None]] = []
    for bt in words:
        if _plain(bt) not in {"bt", "btl", "bl"} or bt.x < width * .60:
            continue
        nearby = [word for word in words if abs(word.y - bt.y) <= max(bt.height * 1.6, width * .014)]
        marks = [word for word in nearby if 0 < bt.x - word.x < width * .11 and _plain(word) in {"m", "marks"}]
        outcomes = [word for word in nearby if 0 < word.x - bt.x < width * .11 and _plain(word) in {"co", "cos"}]
        numbers = [word for word in words if word.x < width * .35 and _plain(word) in {"sl", "sn", "sno", "qn", "qno", "no"}
                   and abs(word.y - bt.y) <= max(bt.height * 2.4, width * .033)]
        if not marks or not outcomes:
            continue
        mark = min(marks, key=lambda word: abs(word.y - bt.y))
        number = min(numbers, key=lambda word: abs(word.y - bt.y), default=None)
        if not width * .014 < bt.x - mark.x < width * .10:
            continue
        candidates.append((bt, mark, number))
    anchored = [number for _, _, number in candidates if number is not None]
    if candidates and not anchored:
        # Some two-part grids leave the header cell above the numbered rows
        # blank. Use a repeated column of visible labels as the left anchor.
        first_y = min(bt.y for bt, _, _ in candidates)
        labels = [word for word in words if word.y > first_y and word.x < width * .24
                  and re.fullmatch(r"[1-9]\d?(?:\.\d{1,2})?[.)]?", word.text.strip())]
        for seed in sorted(labels, key=lambda word: word.x):
            aligned = [word for word in labels if abs(word.x - seed.x) < width * .018]
            if len({word.text.strip(".)") for word in aligned}) >= 3 and max(word.y for word in aligned) - min(
                word.y for word in aligned
            ) > max(word.height for word in aligned) * 3:
                anchored.append(Word("", median(word.x for word in aligned), first_y, seed.height))
                break
    if not anchored:
        return []
    return sorted((_Header(bt.y, (number or min(anchored, key=lambda word: abs(word.y - bt.y))).x,
                           mark.x, bt.x - mark.x, bt.height) for bt, mark, number in candidates), key=lambda item: item.y)


def _landmarks(words: list[Word], headers: list[_Header]) -> tuple[list[tuple[float, str]], float, str | None, bool]:
    """Find printed sections, the first footer, and exam type from the masthead."""
    sections = []
    footer = float("inf")
    top = []
    left, right = headers[0].number, headers[0].marks
    for line in _visual_lines(words):
        y = line[0].y
        full = " ".join(word.text for word in line)
        if y < headers[0].y:
            top.append(full)
        center = " ".join(word.text for word in line if left + 30 < word.x < right)
        normalized = re.sub(r"[^a-z0-9]+", " ", center.casefold()).strip()
        if match := re.match(r"^(?:questions?\s+)?(?:part|section)\s*([ab])\b", normalized):
            sections.append((y, match[1].upper()))
        if y > headers[0].y and (_STOP.search(full) or re.match(r"^(?:bt|bl)\s*[-:]", full, re.I)):
            footer = min(footer, y)
    title = "\n".join(top)
    assessment = "test" if _CIE_TITLE.search(title) else "see" if _SEE_TITLE.search(title) else None
    return sections, footer, assessment, bool(_SOLUTION.search(title))


def _number_labels(words: list[Word], header: _Header, stop: float, footer: float) -> list[Word]:
    """Read printed left-rail anchors bounded by the adjacent marks headers."""
    labels = [word for word in words if abs(word.x - header.number) <= header.separation * .75
              and header.y + .45 * header.height < word.y < min(stop, footer)
              and _LABEL.fullmatch(word.text.strip(".,:; "))]
    words_by_line = _visual_lines(labels)
    result = []
    for line in words_by_line:
        parts = [word.text.strip(".,:; ()") for word in line]
        if len(parts) == 2 and re.fullmatch(r"[1-9]\d?", parts[0]) and re.fullmatch(r"[a-h]", parts[1], re.I):
            word = line[0]
            result.append(Word("".join(parts), word.x, word.y, word.height))
            continue
        result.append(min(line, key=lambda word: abs(word.x - header.number)))
    return result


def _row_prompt(words: list[Word], label: Word, bottom: float, header: _Header) -> str:
    """Read text within a row while excluding its numbering and grading columns."""
    body = [word for word in words if label.y - .85 * max(header.height, label.height) < word.y < bottom
            and header.number + header.separation * .60 < word.x < header.marks - header.separation * .47]
    return " ".join(word.text for line in _visual_lines(body) for word in line).strip(" |:-")


def rows_from_words(words: list[Word], width: int, *, source_page: int, part_a_is_quiz: bool) -> list[ParsedQuestion]:
    """Recover numbered rows from grading columns without guessing an unprinted Part."""
    headers = _headers(words, width)
    if not 1 <= len(headers) <= 4:
        return []
    sections, footer, assessment, solution = _landmarks(words, headers)
    if solution or (not sections and not (assessment == "test" and any(_plain(word) in {"question", "questions"} for word in words))):
        return []
    headers = [header for header in headers if header.y < footer]
    if not headers:
        return []
    first = headers[0]
    earlier_a = next((y for y, part in sections if part == "A" and y < first.y - 3 * first.height), None)
    if earlier_a is not None and any(part == "B" and y <= first.y + first.height * 2 for y, part in sections):
        headers.insert(0, _Header(earlier_a, first.number, first.marks, first.separation, first.height))
    combined = []
    seen: set[tuple[str | None, str, str | None]] = set()
    for index, header in enumerate(headers):
        stop = headers[index + 1].y if index + 1 < len(headers) else footer
        labels = sorted(_number_labels(words, header, stop, footer), key=lambda word: word.y)
        previous: dict[str | None, str] = {}
        for pos, label in enumerate(labels):
            part = next((part for y, part in reversed(sections) if y < label.y - .40 * label.height), None)
            if part is None and sections:
                continue
            match = _LABEL.fullmatch(label.text.strip(".,:; "))
            if match is None:
                continue
            number = match["decimal"] or match["number"] or previous.get(part)
            subpart = (match["subpart"] or match["continuation"] or "").lower() or None
            if not number or (match["continuation"] and part == "A"):
                continue
            if match["number"]:
                previous[part] = number
            next_label = labels[pos + 1].y - .60 * labels[pos + 1].height if pos + 1 < len(labels) else stop
            next_part = next((y - header.height * .5 for y, _ in sections if y > label.y + label.height), stop)
            bottom = min(next_part, stop, next_label, footer)
            marks = [float(word.text) for word in words if abs(word.x - header.marks) < header.separation * .40
                     and label.y - max(label.height, header.height) <= word.y < bottom
                     and re.fullmatch(r"\d{1,2}(?:\.\d)?", word.text) and float(word.text) > 0]
            prompt = _row_prompt(words, label, bottom, header)
            key = (part, number, subpart)
            if len(prompt) < 12 or not re.search(r"[A-Za-z]{3}", prompt) or key in seen:
                continue
            seen.add(key)
            combined.append(ParsedQuestion(
                prompt=prompt, paper_part=part, question_kind="quiz" if part == "A" and part_a_is_quiz else "main",
                question_number=number, subpart=subpart, marks=marks[0] if len(marks) == 1 else None,
                source_page=source_page, assessment_type=assessment, source_extraction_partial=True,
            ))
    if len(combined) < 2 or sum(row.marks is not None for row in combined) < max(1, len(combined) // 3):
        return []
    if {part for _, part in sections} - {row.paper_part for row in combined}:
        return []
    return combined


def rows_from_grades(words: list[Word], width: int, *, source_page: int, part_a_is_quiz: bool) -> list[ParsedQuestion]:
    """Recover two-part scans from aligned M/BT/CO cells when number OCR is unreliable.

    Require independent grade evidence throughout the table. Never invent a
    missing number, marks value or subpart from the number of rows.
    """
    headers = _headers(words, width)
    if len(headers) != 1:
        return []
    header = headers[0]
    sections, footer, assessment, solution = _landmarks(words, headers)
    if solution or [part for _, part in sections] != ["A", "B"]:
        return []
    start, split = sections[0][0], sections[1][0]
    gap = header.separation
    anchors = sorted((word for word in words if max(header.y, start) < word.y < footer
                      and abs(word.x - header.marks) < gap * .74
                      and re.fullmatch(r"0?[1-9]|1\d|20|[sS]", word.text)), key=lambda word: word.y)
    if not 4 <= len(anchors) <= 40 or any(b.y - a.y < header.height * .8 for a, b in zip(anchors, anchors[1:])):
        return []
    supported = sum(any(
        .55 * gap < word.x - anchor.x < 2.65 * gap and abs(word.y - anchor.y) < header.height
        and re.fullmatch(r"(?:L|C[O0])?0?[1-6ISl]", word.text, re.I) for word in words
    ) for anchor in anchors)
    if supported < .75 * len(anchors):
        return []
    result = []
    last_number = None
    for i, anchor in enumerate(anchors):
        part = "A" if anchor.y < split else "B"
        # A small inset prevents a slightly tilted line from absorbing its neighbour.
        top = max(start if part == "A" else split, anchor.y - .75 * header.height)
        end = min(split if part == "A" else footer,
                  anchors[i + 1].y - .75 * header.height if i + 1 < len(anchors) else footer)
        left = header.number + .66 * gap
        body = [word for word in words if top < word.y < end and left < word.x < anchor.x - .45 * gap]
        prompt = " ".join(word.text for line in _visual_lines(body) for word in line).strip(" |:-")
        if len(prompt) < 10 or not re.search(r"[a-zA-Z]{3}", prompt):
            return []
        labels = sorted((word for word in words if abs(word.y - anchor.y) < header.height * .75
                         and abs(word.x - header.number) < gap * .95
                         and _LABEL.fullmatch(word.text.strip("_.() "))), key=lambda word: word.x)
        label = _LABEL.fullmatch("".join(word.text.strip("_.() ") for word in labels))
        number = (label["number"] or label["decimal"]) if label else None
        subpart = label["subpart"] if label else None
        if part == "B" and label:
            if label["continuation"] and last_number and label["continuation"].lower() == "b":
                number, subpart = last_number, "b"
            last_number = number if subpart and subpart.lower() == "a" else None
        else:
            last_number = None
        if subpart:
            prompt = re.sub(r"^" + re.escape(subpart) + r"\)\s+", "", prompt, flags=re.I)
        mark = float(anchor.text) if anchor.text.isdigit() else None
        result.append(ParsedQuestion(
            prompt=prompt, paper_part=part, question_kind="quiz" if part == "A" and part_a_is_quiz else "main",
            question_number=number, subpart=subpart, marks=mark,
            source_page=source_page, assessment_type=assessment, source_extraction_partial=True,
        ))
    if any(sum(row.paper_part == part and row.marks is not None for row in result) < 1 for part in ("A", "B")):
        return []
    return result



def _ocr_words(image: Image, deadline: float) -> list[Word]:
    """Recognize spatial word boxes with a bounded local Tesseract call."""
    import pytesseract

    remaining = deadline - monotonic()
    if remaining <= 0:
        raise RuntimeError("Positioned question table OCR exceeded its time limit")
    data = pytesseract.image_to_data(image, config="--psm 11", output_type=pytesseract.Output.DICT, timeout=min(remaining, 8))
    return [Word(text.strip(), x + w / 2, y + h / 2, h)
            for text, x, y, w, h, conf in zip(data["text"], data["left"], data["top"], data["width"], data["height"], data["conf"])
            if text.strip() and float(conf) >= 25]


def recover_positioned_tables(data: bytes, *, part_a_is_quiz: bool, deadline: float) -> list[ParsedQuestion]:
    """Try coordinate-based extraction on a short photographed question paper."""
    import fitz
    from PIL import Image as PILImage
    from ml.preprocessing.exam_cells import is_answer_sheet

    result: list[ParsedQuestion] = []
    with fitz.open(stream=data, filetype="pdf") as pdf:
        if not 1 <= len(pdf) <= 4:
            return []
        for page in pdf:
            if page.rotation or not page.get_images():
                continue
            clip = page.rect
            image_info = page.get_image_info()
            if len(image_info) == 1:
                contained = page.rect & fitz.Rect(image_info[0]["bbox"])
                if contained.get_area() >= page.rect.get_area() * .25:
                    clip = contained
            scale = min(2000 / max(clip.width, clip.height), 4)
            # Both word streams use the same raster origin and scale.
            words = [Word(text, ((x0 + x1) / 2 - clip.x0) * scale, ((y0 + y1) / 2 - clip.y0) * scale, (y1 - y0) * scale)
                     for x0, y0, x1, y1, text, *_ in page.get_text("words", clip=clip)]
            headers = _headers(words, round(clip.width * scale))
            solution = bool(headers and _landmarks(words, headers)[3])
            if solution or is_answer_sheet(page.get_text(sort=True)) or _SOLUTION.search(" ".join(page.get_text("text").split()[:120])):
                if not result:
                    return []
                continue
            embedded = rows_from_words(words, round(clip.width * scale), source_page=page.number + 1, part_a_is_quiz=part_a_is_quiz)
            raster = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip, colorspace=fitz.csGRAY, alpha=False)
            image = PILImage.frombytes("L", (raster.width, raster.height), raster.samples)
            recognized = rows_from_words(_ocr_words(image, deadline), raster.width, source_page=page.number + 1, part_a_is_quiz=part_a_is_quiz)
            selected: list[ParsedQuestion] = max(
                (embedded, recognized), key=lambda rows: (len(rows), sum(row.marks is not None for row in rows)),
            )
            if not selected:
                selected = rows_from_grades(words, raster.width, source_page=page.number + 1, part_a_is_quiz=part_a_is_quiz)
            result.extend(selected)
    return result
