"""Recover photographed RVCE question tables by reading their visible cells."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from statistics import median
from time import monotonic
from typing import TYPE_CHECKING, Protocol, cast

from ml.preprocessing.ocr_processor import normalize_ocr_text
from ml.preprocessing.exam_positioned_table import recover_positioned_tables
from ml.preprocessing.question_parser import ParsedQuestion

if TYPE_CHECKING:
    from PIL.Image import Image as Raster

    class _GrayscalePixels(Protocol):
        """Describe pixel access for Pillow images in mode L."""

        def __getitem__(self, position: tuple[int, int], /) -> int:
            """Read one grayscale intensity."""
            ...


class ExamTableTextLimit(ValueError):
    """Indicate that recognized cells exceed the configured text budget."""


@dataclass(frozen=True)
class _Word:
    text: str
    x: float
    y: float
    height: float


@dataclass(frozen=True)
class _Header:
    number_x: float
    prompt_x: float
    marks_x: float
    bt_x: float
    part_a_y: float
    part_b_y: float
    text_height: float


def _table_header(words: list[_Word]) -> _Header | None:
    """Find the two printed parts and ordered question, M, BT, and CO columns."""
    for heading in words:
        if heading.text not in {"question", "questions"}:
            continue
        nearby = sorted((word for word in words if abs(word.y - heading.y) <= heading.height), key=lambda word: word.x)
        number_headers = [word for word in nearby if word.x < heading.x and word.text in {"sl", "sno", "qno", "no"}]
        right = [word for word in nearby if word.x > heading.x and word.text in {"m", "marks", "bt", "co"}]
        if not number_headers or [word.text for word in right] not in (["m", "bt", "co"], ["marks", "bt", "co"]):
            continue
        marks, bt, _ = right
        left = 2 * heading.x - (marks.x - (bt.x - marks.x) / 2)
        number_x = number_headers[-1].x
        if not number_x < left < heading.x < marks.x:
            continue
        part_rows: list[tuple[str, float]] = []
        for word in words:
            if not left < word.x < marks.x or word.y <= heading.y:
                continue
            if word.text in {"parta", "partb"}:
                part_rows.append((word.text[-1], word.y))
            elif word.text == "part":
                followers = [other for other in words if other.text in {"a", "b"}
                             and 0 < other.x - word.x < 4 * heading.height
                             and abs(other.y - word.y) < heading.height / 2]
                if len(followers) == 1:
                    part_rows.append((followers[0].text, word.y))
        part_rows.sort(key=lambda part: part[1])
        if [part for part, _ in part_rows] == ["a", "b"]:
            return _Header(number_x, left, marks.x, bt.x, part_rows[0][1], part_rows[1][1], heading.height)
    return None


def _rule_rows(image: Raster, left: int, right: int, start: int, stop: int) -> list[int]:
    """Locate long horizontal strokes in a narrow column strip, allowing slight skew."""
    pixels = cast("_GrayscalePixels | None", image.load())
    columns = range(max(0, left), min(image.width, right), 2)
    rows = range(max(3, start), min(image.height - 3, stop))
    if not columns or not rows or pixels is None:
        return []
    threshold = median(pixels[x, y] for x in columns[::3] for y in rows[::7]) - 24
    groups: list[list[int]] = []
    for y in rows:
        dark_columns = sum(min(pixels[x, y + dy] for dy in range(-2, 3)) < threshold for x in columns)
        if dark_columns < len(columns) * 0.67:
            continue
        if not groups or y > groups[-1][-1] + 4:
            groups.append([])
        groups[-1].append(y)
    return [round(median(group)) for group in groups]


def _row_bounds(image: Raster, header: _Header, word_marks: list[_Word]) -> list[tuple[int, int]]:
    """Pair visual table rules in the number and marks columns through the last mark."""
    if not word_marks:
        return []
    gap = header.prompt_x - header.number_x
    marks_gap = header.bt_x - header.marks_x
    start = round(header.part_a_y - 2 * header.text_height)
    last_mark = max(word.y for word in word_marks)
    stop = round(last_mark + 7 * header.text_height)
    left_rules = _rule_rows(image, round(header.number_x - .27 * gap), round(header.number_x + .58 * gap), start, stop)
    right_rules = _rule_rows(image, round(header.marks_x - .32 * marks_gap), round(header.marks_x + .40 * marks_gap), start, stop)
    left_start = next((index - 1 for index, y in enumerate(left_rules) if y > header.part_a_y), -1)
    right_start = next((index - 1 for index, y in enumerate(right_rules) if y > header.part_a_y), -1)
    if left_start < 0 or right_start < 0:
        return []
    right_end = next((index for index, y in enumerate(right_rules) if y > last_mark), -1)
    right = right_rules[right_start:right_end + 1]
    left = left_rules[left_start:left_start + len(right)]
    if not 5 <= len(right) <= 32 or len(left) != len(right):
        return []
    if any(abs(a - b) > header.text_height for a, b in zip(left, right)):
        return []
    return list(zip(left, right))


def _row_cells(
    image: Raster, header: _Header, bounds: list[tuple[int, int]],
) -> tuple[list[int], list[list[float]]]:
    """Trace curved rules using a dark stroke that spans the question column."""
    left = round(header.number_x)
    right = round(header.marks_x)
    anchors = [round(left + (right - left) * i / 8) for i in range(9)]
    samples = range(round(header.prompt_x), right - round(header.text_height), 3)
    pixels = cast("_GrayscalePixels | None", image.load())
    if len(samples) < 24 or pixels is None:
        return anchors, []
    trace_width = round(header.text_height * 1.3)
    fractions = [(x, (x - left) / (right - left)) for x in samples]
    traced = []
    for y_left, y_right in bounds:
        def rule_y(fraction: float, bend: int) -> float:
            """Interpolate the endpoints and adjust the center for photographed page curvature."""
            return y_left + fraction * (y_right - y_left) + 4 * fraction * (1 - fraction) * bend

        background = median(
            pixels[x, min(image.height - 1, max(0, round(rule_y(t, 0)) + dy))]
            for x, t in fractions[::4] for dy in (-20, -10, 10, 20)
        )
        threshold = background - 24
        best = (0, 0, 0)
        for bend in range(-trace_width, trace_width + 1):
            score = sum(
                any(pixels[x, min(image.height - 1, max(0, round(rule_y(t, bend)) + dy))] < threshold
                    for dy in (-2, -1, 0, 1, 2))
                for x, t in fractions
            )
            best = max(best, (score, -abs(bend), bend))
        if best[0] < len(samples) * .65:
            return anchors, []
        traced.append([rule_y((x - left) / (right - left), best[2]) for x in anchors])
    return anchors, traced


def _crop_cell(image: Raster, anchors: list[int], top: list[float], bottom: list[float], left: int, right: int) -> Raster:
    """Flatten a curved prompt cell to keep text lines level for OCR."""
    from PIL import Image, ImageOps

    def interpolate(x: int, boundary: list[float]) -> float:
        """Interpolate neighboring rule samples or extrapolate across the narrow outer cells."""
        segment = next((i for i, edge in enumerate(anchors[1:]) if x <= edge), len(anchors) - 2)
        fraction = (x - anchors[segment]) / (anchors[segment + 1] - anchors[segment])
        return boundary[segment] + fraction * (boundary[segment + 1] - boundary[segment])

    points = [left, *(x for x in anchors if left < x < right), right]
    upper = [round(interpolate(x, top) + 2) for x in points]
    lower = [round(interpolate(x, bottom) - 2) for x in points]
    if min(b - a for a, b in zip(upper, lower)) <= 3:
        raise ValueError("Overlapping rules in the photographed question table")
    height = round(median(b - a for a, b in zip(upper, lower)))
    out = Image.new("L", (right - left, height), 255)
    for index, (x1, x2) in enumerate(zip(points, points[1:])):
        quad = (x1, upper[index], x1, lower[index], x2, lower[index + 1], x2, upper[index + 1])
        strip = image.transform((x2 - x1, height), Image.Transform.QUAD, quad, Image.Resampling.BICUBIC, fillcolor=255)
        out.paste(strip, (x1 - left, 0))
    adjusted = ImageOps.autocontrast(out)
    # Include the quiet margins in the paper tone so OCR does not detect the crop itself as a block of ink.
    paper_tone = round(median(cast(int, adjusted.getpixel((x, y)))
                              for x in range(0, adjusted.width, 11) for y in range(0, height, 5)))
    cleaned = adjusted.point(lambda value: 255 if value >= paper_tone * .84 else value)
    return ImageOps.expand(cleaned, border=12, fill=255)


def _prompt_right_edge(image: Raster, header: _Header, top: int, bottom: int) -> int:
    """Locate the separator before the marks cell without admitting marks into the prompt."""
    pixels = cast("_GrayscalePixels | None", image.load())
    gap = header.bt_x - header.marks_x
    start, end = round(header.marks_x - .55 * gap), round(header.marks_x - .16 * gap)
    samples = range(top + 5, bottom - 4, 2)
    if pixels is None or not samples:
        return start
    threshold = median(pixels[x, y] for x in range(start, end, 3) for y in samples) - 16
    scores = {x: sum(min(pixels[x + offset, y] for offset in (-1, 0, 1)) < threshold for y in samples)
              for x in range(start, end)}
    edge = max(scores, key=scores.__getitem__)
    return edge - 1 if scores[edge] >= len(samples) * .65 else round(header.marks_x - .44 * gap)


def _fill_ordered_labels(rows: list[tuple[str, int | None, str, float]]) -> list[tuple[str, int, bool, str, float]] | None:
    """Recover unreadable integer labels only with a corroborating printed sequence and visible rows."""
    result: list[tuple[str, int, bool, str, float]] = []
    for part in ("A", "B"):
        section = [(label, prompt, marks) for row_part, label, prompt, marks in rows if row_part == part]
        offsets = {label - index for index, (label, _, _) in enumerate(section) if label is not None}
        gaps = [index for index, (label, _, _) in enumerate(section) if label is None]
        if not section or len(offsets) != 1 or len(gaps) > 2 or (gaps and len(section) - len(gaps) < 3):
            return None
        if len(gaps) == 2 and gaps != [0, len(section) - 1]:
            return None
        offset = offsets.pop()
        if offset < 1:
            return None
        result.extend((part, offset + index, label is None, prompt, marks) for index, (label, prompt, marks) in enumerate(section))
    return result


def _recover_curved_table(data: bytes, *, part_a_is_quiz: bool, max_chars: int) -> Sequence[ParsedQuestion]:
    """Use local OCR on individual cells of a bounded, single-page two-part marks table."""
    try:
        import fitz
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("OCR dependencies are missing") from exc

    deadline = monotonic() + 35

    def read_cell(cell: Raster, *, short: bool) -> str:
        """Bound each Tesseract call and the combined table OCR work."""
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise RuntimeError("Question table OCR exceeded its time limit")
        return pytesseract.image_to_string(cell, config="--psm 7" if short else "--psm 6", timeout=min(remaining, 6))

    with fitz.open(stream=data, filetype="pdf") as document:
        if len(document) != 1 or document[0].rotation != 0:
            return []
        page = document[0]
        scale = min(1600 / max(page.rect.width, page.rect.height), 3)
        words = [
            _Word(re.sub(r"[^a-z0-9.]", "", text.casefold()).rstrip("."), (x1 + x2) * scale / 2,
                  (y1 + y2) * scale / 2, (y2 - y1) * scale)
            for x1, y1, x2, y2, text, *_ in page.get_text("words")
        ]
        header = _table_header([replace(word, text=word.text.replace(".", "")) for word in words])
        if header is None or header.text_height < 7:
            return []
        pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY, alpha=False)
        image = Image.frombytes("L", (pixmap.width, pixmap.height), pixmap.samples)
        top_text = page.get_text("text", clip=fitz.Rect(0, 0, page.rect.width, header.part_a_y / scale))

    marks_gap = header.bt_x - header.marks_x
    word_marks = [word for word in words if abs(word.x - header.marks_x) <= marks_gap * .42
                  and word.y > header.part_a_y and re.fullmatch(r"\d{1,3}(?:\.\d+)?", word.text)]
    bounds = _row_bounds(image, header, word_marks)
    if not bounds:
        return []
    anchors, rules = _row_cells(image, header, bounds)
    if not rules:
        return []
    gap = header.prompt_x - header.number_x
    number_left, number_right = round(header.number_x - .21 * gap), round(header.prompt_x - .36 * gap)
    prompt_left = round(header.prompt_x - .16 * gap)
    rows: list[tuple[str, int | None, str, float]] = []
    total_chars = 0
    for index, ((left_top, right_top), (left_end, right_end)) in enumerate(zip(bounds, bounds[1:])):
        if any(left_top < marker < left_end for marker in (header.part_a_y, header.part_b_y)):
            continue
        part = "A" if left_top < header.part_b_y else "B"
        marks = [float(word.text) for word in word_marks if right_top <= word.y < right_end]
        if len(marks) != 1:
            return []
        labels = [int(word.text) for word in words if number_left <= word.x <= number_right
                  and left_top <= word.y < left_end and re.fullmatch(r"[1-9]\d{0,2}", word.text)]
        if len(labels) > 1:
            return []
        label = labels[0] if labels else None
        prompt_right = _prompt_right_edge(image, header, right_top, right_end)
        body = _crop_cell(image, anchors, rules[index], rules[index + 1], prompt_left, prompt_right)
        short = right_end - right_top <= 1.5 * header.text_height
        prompt = " ".join(normalize_ocr_text(read_cell(body, short=short)).split()).strip("| ")
        if len(prompt) < 12 or not re.search(r"[A-Za-z]{2}", prompt):
            return []
        total_chars += len(prompt)
        if total_chars > max_chars:
            raise ExamTableTextLimit("Question table OCR text exceeds the configured extraction limit")
        rows.append((part, label, prompt, marks[0]))

    labeled = _fill_ordered_labels(rows)
    if not labeled:
        return []
    assessment = "test" if re.search(r"\bCIE\s*[-–—:\x13]?\s*(?:I{1,3}|\d{1,2})\b", top_text, re.IGNORECASE) else None
    return [
        ParsedQuestion(prompt=prompt, paper_part=part, question_kind="quiz" if part == "A" and part_a_is_quiz else "main",
                       question_number=str(label), marks=marks, source_page=1, assessment_type=assessment,
                       source_label_inferred=inferred)
        for part, label, inferred, prompt, marks in labeled
    ]


def recover_exam_table(data: bytes, *, part_a_is_quiz: bool, max_chars: int) -> Sequence[ParsedQuestion]:
    """Prefer complete cell recovery and otherwise try anchored, reviewable table rows."""
    import fitz
    from ml.preprocessing.exam_cells import is_answer_sheet
    from ml.preprocessing.exam_quality import review_rows

    # Never revive rejected schemes simply because the first pass had no rows.
    with fitz.open(stream=data, filetype="pdf") as document:
        if not 1 <= len(document) <= 4 or is_answer_sheet(document[0].get_text(sort=True)):
            return []
    deadline = monotonic() + 45
    try:
        recovered = _recover_curved_table(data, part_a_is_quiz=part_a_is_quiz, max_chars=max_chars)
    except ExamTableTextLimit:
        raise
    except ValueError:
        recovered = []
    if recovered:
        return review_rows(list(recovered))
    recovered = recover_positioned_tables(data, part_a_is_quiz=part_a_is_quiz, deadline=deadline)
    if sum(len(row.prompt) for row in recovered) > max_chars:
        raise ExamTableTextLimit("Question table OCR text exceeds the configured extraction limit")
    return review_rows(list(recovered))
