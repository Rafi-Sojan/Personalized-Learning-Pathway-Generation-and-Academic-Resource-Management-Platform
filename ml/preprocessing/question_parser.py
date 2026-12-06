"""Parse question papers without mixing answer schemes or administrative text into questions."""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from statistics import median


_PAGE_MARKER = re.compile(r"^\s*\[\[PAGE\s+(\d+)\]\]\s*$", re.IGNORECASE)
_PART_HEADER = re.compile(r"\bPART\s*[-:–—]?\s*([A-D])\b", re.IGNORECASE)
_SOLUTION_PAGE_HEADING = re.compile(
    r"^\s*(?:CIE\s*[-:–—]?\s*(?:I{1,3}|\d+)\s*[-:–—]?\s+)?"
    r"(?:scheme\s*(?:and|&)\s*solutions?|scheme\s+of\s+evaluation|"
    r"model\s+answers?|answer\s+keys?|solutions?\s+and\s+scheme)\b",
    re.IGNORECASE | re.MULTILINE,
)
_QUESTION_PAPER_HEADER = re.compile(r"\b(?:CIE\s*[-:–—]?\s*(?:I{1,3}|\d+)\s*:\s*)?QUESTION\s+PAPER\b", re.IGNORECASE)
_SEE_TITLE = (
    r"(?:semester\s+end\s+examinations?|B\.?\s*E\.?\s+"
    r"(?:(?:regular\s*/\s*supplementary|regular|supplementary)\s+)?examinations?)"
)
_SEE_HEADER = re.compile(rf"\b{_SEE_TITLE}\b", re.IGNORECASE)
_CIE_HEADER = re.compile(r"\bCIE\s*[-:–—]?\s*(?P<number>I{1,3}|\d+)\b", re.IGNORECASE)
_CIE_TABLE_HEADER = re.compile(
    r"(?:^[ \t]*| {3,})CIE[ \t]*[-:–—]?[ \t]*(?P<number>I{1,3}|\d+)"
    r"(?:[ \t]+Maximum[ \t]+marks\b.*|[ \t]*)$",
    re.IGNORECASE | re.MULTILINE,
)
_CIE_IMPROVEMENT_HEADER = re.compile(r"\bImprovement\s+CIE\s*\(Quiz\s*&\s*Test\)", re.IGNORECASE)
_COURSE_CODE_HEADER = re.compile(r"\bCourse\s+code\b", re.IGNORECASE)
_ASSESSMENT_PAGE_DECORATION = re.compile(
    rf"^\s*(?:(?:[IVX]+|\d+)\s+SEMESTER\s+)?(?:{_SEE_TITLE}|"
    r"CIE\s*[-:–—]?\s*(?:I{1,3}|\d+))\b.*$",
    re.IGNORECASE,
)
_INSTRUCTIONS_HEADER = re.compile(r"^\s*Instructions?\s+to\s+(?:the\s+)?candidates?\s*:?\s*$", re.IGNORECASE)
_QUESTION_AREA_STOP = re.compile(
    r"^\s*(?:COURSE\s+OUTCOMES?|CO\s*-?\s*PO\s+MAPPING|BLOOM'?S?\s+TAXONOMY|"
    r"RUBRIC\s+FOR|SCHEME\s*(?:AND|&)\s*SOLUTION)\b",
    re.IGNORECASE,
)
_PAPER_METADATA = re.compile(
    r"^\s*(?:R\.?\s*V\.?\s+COLLEGE|DEPARTMENT\s+OF|COURSE\s*:|\(CODE\)|"
    r"DATE\s*:|DURATION\s*:|STAFF\s*:|NAME\s*:|USN\s*:|SECTION\s*:|"
    r"TIME\s*:|MAXIMUM\s+MARKS\s*:|CIE\b.*QUESTION\s+PAPER|QUESTION\s+PAPER|"
    r"SL\.?\s*NO\.?|Q\.?\s*NO\.?|QUESTIONS?\s+MARKS|"
    r"MARKS?\s+(?:BTL?|L\d)|L1\s+L2\s+L3|ANSWER\s+ALL\s+QUESTIONS)\b",
    re.IGNORECASE,
)
_COLUMN_ONLY_MARKS = re.compile(
    r"^\s*(\d{1,3}(?:\.\d+)?)\s+(?:L?\d|[1-6])(?:\s+(?:CO)?[\d,]+)?\s*$",
    re.IGNORECASE,
)
_INLINE_MARKS_WITH_COLUMNS = re.compile(
    r"\s+(\d{1,3}(?:\.\d+)?)\s+(?:L?\d|[1-6])(?:\s+(?:CO)?[\d,]+)?\s*$",
    re.IGNORECASE,
)
_BRACKETED_MARKS = re.compile(
    r"\s*(?:\((\d+(?:\.\d+)?)\s*(?:marks?|M)?\)|\[(\d+(?:\.\d+)?)\s*(?:marks?|M)?\])\s*$",
    re.IGNORECASE,
)
_PLAIN_MARKS = re.compile(r"\s+(0[1-9]|1\d|20)\s*$")
_FIGURE_CAPTION = re.compile(
    r"^\s*(?:fig(?:ure)?\.?\s*)\d+(?:\.\d+)?(?:\s+(0[1-9]|1\d|20))?\s*$",
    re.IGNORECASE,
)
_IGNORED_SEPARATOR = re.compile(r"^\s*(?:OR|AND|TURN\s+OVER|P\.?T\.?O\.?)\s*$", re.IGNORECASE)
_TABLE_INLINE_PART = re.compile(r"^(\d{1,3}\.\d{1,3}) {3,}(PART\s*[-–:]?\s*A)\s*$", re.IGNORECASE)
_TABLE_MARKS = re.compile(
    r" {2,}(\d{1,2}(?:\.\d+)?) +(L?[1-6]|[Il]) +((?:CO)?(?:[1-6](?:,[1-6])*|[Il]))\s*$",
)
_TABLE_NUMBERED_LINE = re.compile(r"^ {0,12}\d{1,3}(?:\.\d{1,3}|[a-h]|\([a-h]\))?[.)]? {2,}", re.IGNORECASE)
_TABLE_SINGLE_MARK = re.compile(r" {4,}(\d{1,2}(?:\.\d+)?)\s*$")
_TABLE_FOOTER = re.compile(
    r"^\s*(?:B\s*T\s*[-–]\s*Blooms\b|Marks\s+Distribution\b|"
    r"""[*"'“”\s]*ALL\s+THE\s+BEST[!*"'“”\s]*$)""",
    re.IGNORECASE,
)
_TABLE_DECIMAL_ROW = re.compile(r"^(?:\d{1,3} {2,})?\d{1,3}\.\d{1,3}(?: {2,}|\s*$)")
_TABLE_OCR_FIRST_LABEL = re.compile(r"^[Il]([a-h](?:[.)])?)?(?= {2,}\S)")
_TABLE_OCR_SECOND_SUBPART = re.compile(r"^(\d{1,3})\(6\) {2,}(\S.*)$")
_TABLE_SUBPART_ROW = re.compile(r"^([a-hA-H]) {3,}(\S.*)$")
_TABLE_DETACHED_SUBPART = re.compile(r"^( {0,8})(\d{1,3})([a-g])$", re.IGNORECASE)
_TABLE_RIGHT_FRAGMENT = re.compile(r"(?:L?[0-9Il]{1,2})(?: +(?:L?[0-9Il]{1,2})){0,2}$")


@dataclass(frozen=True)
class ParsedQuestion:
    """A source-located question together with printed section and assessment metadata."""

    prompt: str
    paper_part: str | None
    question_kind: str
    question_number: str | None = None
    subpart: str | None = None
    marks: float | None = None
    source_page: int | None = None
    question_format: str = "unknown"
    assessment_type: str | None = None


@dataclass(frozen=True)
class _QuestionStart:
    """Internal representation of a printed question-number token."""

    number: str
    subpart: str | None
    remainder: str


def _split_pages(text: str) -> list[tuple[int | None, str]]:
    """Split marker-delimited extraction text while preserving unmarked legacy input."""
    pages: list[tuple[int | None, list[str]]] = []
    current_page: int | None = None
    current_lines: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        marker = _PAGE_MARKER.match(line)
        if marker:
            if current_lines or current_page is not None:
                pages.append((current_page, current_lines))
            current_page = int(marker.group(1))
            current_lines = []
        else:
            current_lines.append(line)
    if current_lines or current_page is not None:
        pages.append((current_page, current_lines))
    return [(page, "\n".join(lines)) for page, lines in pages] or [(None, text)]


def _assessment_from_page(paper_identity: str | None, previous: str | None) -> str | None:
    """Carry an assessment across continuation pages and reset it at a new paper boundary."""
    if paper_identity is None:
        return previous
    if paper_identity.startswith("cie:"):
        return "test"
    if paper_identity == "see":
        return "see"
    return None


def _question_paper_identity(page_text: str) -> str | None:
    """Return a stable structural paper key so repeated page headers do not split open questions."""
    question_header = _QUESTION_PAPER_HEADER.search(page_text)
    has_parts = _PART_HEADER.search(page_text)
    # Standalone CIE titles are common in RVCE marks tables. Require both course
    # metadata and a printed section before using these shorter mastheads.
    has_course_table = has_parts and _COURSE_CODE_HEADER.search(page_text)
    cie_match = _CIE_HEADER.search(page_text) if question_header else None
    if cie_match is None and has_course_table:
        cie_match = _CIE_TABLE_HEADER.search(page_text)
    if cie_match:
        printed_number = cie_match.group("number").upper()
        normalized_number = {"I": "1", "II": "2", "III": "3"}.get(printed_number, printed_number)
        return f"cie:{normalized_number}"
    if _SEE_HEADER.search(page_text) and has_parts:
        return "see"
    if has_course_table and _CIE_IMPROVEMENT_HEADER.search(page_text):
        return "cie:improvement"
    if question_header:
        return "question-paper"
    return None


def _has_solution_page_heading(page_text: str) -> bool:
    """Identify only an early structural solution heading without treating later question prose as page metadata."""
    inspected_lines = 0
    for raw_line in page_text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        # A structural Part or numbered question begins the question area. A
        # later phrase such as "Model answers should..." belongs to prompt
        # text and must never discard the complete page.
        if _PART_HEADER.match(line) or re.match(r"^(?:Q(?:UESTION)?\s*)?\d{1,3}(?:\s*[.):]|\s+[A-Za-z])", line, re.IGNORECASE):
            return False
        if _SOLUTION_PAGE_HEADING.match(line):
            return True
        inspected_lines += 1
        if inspected_lines >= 12:
            return False
    return False


def _part_from_line(line: str) -> str | None:
    """Read a structural Part heading without reacting to prose that merely mentions a part."""
    match = _PART_HEADER.search(line)
    if match and (line.upper().startswith("PART") or re.match(r"^SL\.?\s*NO", line, re.IGNORECASE)):
        return match.group(1).upper()
    return None


def _question_start(
    line: str, last_number: str | None, current_part: str | None, *, table_label: bool = False,
) -> _QuestionStart | None:
    """Recognize RVCE table numbering, decimal quiz items, and continued subparts."""
    if table_label and current_part == "A" and re.fullmatch(r"\d{1,3}\.\d{1,3}", line):
        return _QuestionStart(line, None, "")
    if table_label and last_number and current_part == "B" and re.fullmatch(r"[a-hA-H]", line):
        return _QuestionStart(last_number, line.lower(), "")
    patterns: tuple[tuple[re.Pattern[str], str], ...] = (
        (re.compile(r"^\s*(?:\d{1,3}\s+)?(\d{1,3}\.\d{1,3})\s+(.+)$"), "decimal"),
        (re.compile(r"^\s*(\d{1,3})\s*\.\s*([a-h])(?:\s+|[.)]\s*|$)(.*)$", re.IGNORECASE), "subpart"),
        (re.compile(r"^\s*(\d{1,3})\s*\(([a-h])\)\s*(.*)$", re.IGNORECASE), "subpart"),
        (re.compile(r"^\s*(\d{1,3})([a-h])(?:\s+|[.)]\s*|$)(.*)$", re.IGNORECASE), "subpart"),
        (re.compile(r"^\s*(\d{1,3})\s+([a-h])\s+(.+)$", re.IGNORECASE), "subpart"),
        (re.compile(r"^\s*(?:Q(?:UESTION)?\s*)?(\d{1,3})\s*[.):]\s*(.*)$", re.IGNORECASE), "number"),
        (re.compile(r"^\s*(?:Q(?:UESTION)?\s*)?(\d{1,3})\s+([A-Z_].*)$"), "number"),
    )
    for pattern, kind in patterns:
        match = pattern.match(line)
        if not match:
            continue
        if kind == "decimal":
            return _QuestionStart(match.group(1), None, match.group(2).strip())
        if kind == "subpart":
            return _QuestionStart(match.group(1), match.group(2).lower(), match.group(3).strip())
        return _QuestionStart(match.group(1), None, match.group(2).strip())
    continued = re.match(r"^\s*([a-h])\s+(?=[A-Z_])(.*)$", line)
    if continued and last_number and current_part == "B":
        return _QuestionStart(last_number, continued.group(1).lower(), continued.group(2).strip())
    return None


def _clean_prompt_line(line: str, *, table_layout: bool = False) -> tuple[str, float | None]:
    """Remove mark/BT/CO columns and return any mark value printed on the line."""
    compact = re.sub(r"\s+", " ", line).strip()
    if not compact or _IGNORED_SEPARATOR.match(compact):
        return "", None
    figure = _FIGURE_CAPTION.match(compact)
    if figure:
        return "", float(figure.group(1)) if figure.group(1) and not table_layout else None
    if table_layout:
        return compact, None
    column_only = _COLUMN_ONLY_MARKS.match(compact)
    if column_only:
        return "", float(column_only.group(1))
    for pattern in (_INLINE_MARKS_WITH_COLUMNS, _BRACKETED_MARKS, _PLAIN_MARKS):
        match = pattern.search(compact)
        if match:
            value = next(group for group in match.groups() if group is not None)
            return compact[: match.start()].rstrip(" \t-:"), float(value)
    return compact, None


def _table_marks_columns(page_lines: list[str], page_width: int) -> tuple[float, float, float] | None:
    """Locate repeated M/BT/CO columns before interpreting trailing numeric text as marks."""
    matches = [
        match
        for line in page_lines
        if (match := _TABLE_MARKS.search(line)) and match.start(1) >= page_width * 0.35
    ]
    if len(matches) < 3:
        return None
    center = median(match.start(1) for match in matches)
    stable = [match for match in matches if abs(match.start(1) - center) <= page_width * 0.08]
    if len(stable) < 3:
        return None
    return center, median(match.start(2) for match in stable), median(match.start(3) for match in stable)


def _aligned_single_mark(line: str, columns: tuple[float, float, float], page_width: int) -> re.Match[str] | None:
    """Recover a lone M cell on an explicitly numbered CIE line with established columns."""
    label = _TABLE_NUMBERED_LINE.match(line)
    mark = _TABLE_SINGLE_MARK.search(line)
    if label is None or mark is None or mark.start(1) < label.end():
        return None
    # Keep the mark strictly closer to M than to the neighboring BT column.
    margin = min(page_width * 0.025, (columns[1] - columns[0]) / 2)
    return mark if abs(mark.start(1) - columns[0]) < margin else None


def _rejoin_detached_table_subparts(
    lines: list[str], page_width: int, marks_column: float, start_index: int,
) -> None:
    """Restore an explicit left-column label when its scored prompt precedes it in the text layer."""
    margin = page_width * 0.08
    for index in range(start_index + 2, len(lines) - 1):
        label = _TABLE_DETACHED_SUBPART.fullmatch(lines[index].rstrip())
        if _part_from_line(lines[index].strip()) or _TABLE_FOOTER.match(lines[index]):
            break
        if label is None:
            continue
        indent, number, subpart = label.groups()
        previous = lines[index - 1]
        marks = _TABLE_MARKS.search(previous)
        if marks is None or abs(marks.start(1) - marks_column) > margin:
            continue
        body = previous[:marks.start()]
        prompt_indent = len(body) - len(body.lstrip())
        if prompt_indent < len(label.group()) + 2 or not re.match(r"^\s*[A-Za-z]{2}", body):
            continue
        # Require the immediately following sibling to corroborate the
        # displaced label. Skip only a single detached right-column fragment.
        next_index = index + 1
        fragment = lines[next_index]
        if (
            len(fragment) - len(fragment.lstrip()) >= marks_column - margin
            and _TABLE_RIGHT_FRAGMENT.fullmatch(fragment.strip())
        ):
            next_index += 1
        if next_index >= len(lines):
            break
        sibling = chr(ord(subpart.lower()) + 1)
        if not re.match(rf"^ {{0,8}}{number}{sibling} {{2,}}\S", lines[next_index], re.IGNORECASE):
            continue
        lines[index - 1] = f"{indent}{number}{subpart.lower()}".ljust(prompt_indent) + previous.lstrip()
        for detached_index in range(index, next_index):
            lines[detached_index] = ""


def parse_question_records(
    text: str, *, part_a_is_quiz: bool = False, table_layout: bool = False,
    plain_pages: Collection[int] = (),
) -> list[ParsedQuestion]:
    """Parse printed questions, excluding answer schemes and preserving source coordinates."""
    records: list[ParsedQuestion] = []
    question_pages: list[tuple[int | None, str, str | None]] = []
    current_part: str | None = None
    current_assessment: str | None = None
    current_lines: list[str] = []
    current_number: str | None = None
    current_subpart: str | None = None
    current_marks: float | None = None
    see_table_marks: list[float] = []
    current_page: int | None = None
    question_page: int | None = None
    question_assessment: str | None = None
    question_in_table = False
    last_major_number: str | None = None
    current_paper_identity: str | None = None
    in_solution_pages = False
    awaiting_part_after_instructions = False
    decimal_quiz_labels = False

    def flush_question() -> None:
        """Append one normalized question when the active buffer contains a real prompt."""
        nonlocal current_lines, current_marks, current_number, current_subpart, question_page, question_assessment
        prompt = re.sub(r"\s+", " ", " ".join(current_lines)).strip(" \t-:")
        if question_in_table and question_assessment == "see":
            # A printed SEE row has one M/BT/CO triplet. Extra triplets can
            # belong to a neighboring row displaced by the text layer.
            anchored_agreement = current_marks is not None and set(see_table_marks) == {current_marks}
            current_marks = see_table_marks[0] if len(see_table_marks) == 1 or anchored_agreement else None
        if len(prompt) >= 4 and re.search(r"[A-Za-z]", prompt):
            kind = "quiz" if current_part == "A" and part_a_is_quiz else "main"
            records.append(
                ParsedQuestion(
                    prompt=prompt[:20_000],
                    paper_part=current_part,
                    question_kind=kind,
                    question_number=current_number,
                    subpart=current_subpart,
                    marks=current_marks,
                    source_page=question_page,
                    # Preserve the identity printed when the question began.
                    # A continuation page can contain a different header or a
                    # PDF-extraction artefact and must not relabel this row.
                    assessment_type=question_assessment,
                )
            )
        current_lines = []
        current_marks = None
        see_table_marks.clear()
        current_number = None
        current_subpart = None
        question_page = None
        question_assessment = None

    for page_number, page_text in _split_pages(text.strip()):
        has_solution_header = _has_solution_page_heading(page_text)
        paper_identity = _question_paper_identity(page_text)
        has_question_header = paper_identity is not None
        if has_solution_header:
            flush_question()
            in_solution_pages = True
            continue
        if has_question_header:
            # A CIE/SEE masthead frequently repeats on a continuation page.
            # Preserve the open question only when the page identifies the
            # same paper; an identifier such as CIE 2 must remain a boundary.
            repeated_paper_header = (
                current_number is not None
                and current_paper_identity == paper_identity
            )
            if not repeated_paper_header:
                flush_question()
                current_part = None
                last_major_number = None
                awaiting_part_after_instructions = False
                decimal_quiz_labels = False
            in_solution_pages = False
            current_paper_identity = paper_identity
        if in_solution_pages:
            continue
        current_assessment = _assessment_from_page(paper_identity, current_assessment)
        if not table_layout:
            question_pages.append((page_number, page_text, current_assessment))
        current_page = page_number
        page_in_table = table_layout and page_number not in plain_pages
        page_lines = page_text.splitlines()
        page_width = max((len(line.rstrip()) for line in page_lines), default=0)
        marks_columns = _table_marks_columns(page_lines, page_width) if page_in_table else None
        for line_index, raw_line in enumerate(page_lines):
            table_marks = None
            if page_in_table:
                if _TABLE_FOOTER.match(raw_line):
                    flush_question()
                    break
                marks_match = _TABLE_MARKS.search(raw_line)
                if marks_match and marks_columns and marks_match.start(1) >= page_width * 0.35:
                    aligned = [abs(marks_match.start(index) - column) <= page_width * 0.08 for index, column in enumerate(marks_columns, start=1)]
                    # A skewed scan can displace the first cell while BT and CO remain aligned.
                    if aligned[0] or (aligned[1] and aligned[2]):
                        table_marks = float(marks_match.group(1))
                        raw_line = raw_line[:marks_match.start()]
                if marks_match is None and marks_columns and current_part in {"A", "B"} and current_assessment == "test":
                    single_mark = _aligned_single_mark(raw_line, marks_columns, page_width)
                    if single_mark:
                        table_marks = float(single_mark.group(1))
                        raw_line = raw_line[:single_mark.start()]
            part_label = _TABLE_INLINE_PART.fullmatch(raw_line.strip()) if page_in_table else None
            if part_label:
                raw_line = part_label.group(2)
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                if table_marks is not None and question_assessment == "see" and question_page == current_page:
                    see_table_marks.append(table_marks)
                continue
            if _QUESTION_AREA_STOP.match(line):
                flush_question()
                break
            if _INSTRUCTIONS_HEADER.match(line):
                flush_question()
                awaiting_part_after_instructions = True
                continue
            part = _part_from_line(line)
            if part:
                # RVCE papers sometimes repeat the same Part heading at the
                # top of a continuation page. It is page decoration, not a
                # new question boundary, when a question is already open.
                if part == current_part and current_number is not None and part_label is None:
                    continue
                flush_question()
                current_part = part
                # A standalone `a` through `h` is only meaningful after a
                # major number in this same printed section. Do not carry a
                # Part A number into a fresh Part B section.
                last_major_number = None
                awaiting_part_after_instructions = False
                if page_in_table and part == "A":
                    label_count = 0
                    for following in page_lines[line_index + 1:]:
                        if _part_from_line(following.strip()) or _TABLE_FOOTER.match(following):
                            break
                        if _TABLE_DECIMAL_ROW.match(following.lstrip()):
                            label_count += 1
                        if label_count >= 2:
                            break
                    decimal_quiz_labels = part_label is not None or label_count >= 2
                if marks_columns and part == "B":
                    _rejoin_detached_table_subparts(page_lines, page_width, marks_columns[0], line_index)
                if part_label:
                    current_number = part_label.group(1)
                    question_page = current_page
                    question_assessment = current_assessment
                    question_in_table = page_in_table
                continue
            if awaiting_part_after_instructions:
                continue
            if _ASSESSMENT_PAGE_DECORATION.match(line):
                continue
            if _PAPER_METADATA.match(line) or re.search(r"\bSemester\s*:\s*", line, re.IGNORECASE):
                continue
            column_marks = _COLUMN_ONLY_MARKS.match(line) if not page_in_table else None
            if column_marks and current_number is not None:
                current_marks = float(column_marks.group(1))
                continue
            # Short labels are ambiguous away from the left question-number columns.
            table_label = page_in_table and len(raw_line) - len(raw_line.lstrip()) <= page_width * 0.1
            if table_label and last_major_number in (None, "1"):
                stripped = raw_line.lstrip()
                ocr_label = _TABLE_OCR_FIRST_LABEL.match(stripped)
                if ocr_label and (
                    (current_part == "A" and not decimal_quiz_labels and ocr_label.group(1) is None)
                    or (current_part == "B" and ocr_label.group(1) is not None)
                ):
                    line = "1" + line[1:]
                    if re.match(r"^1[a-h]\)\s", line):
                        line = line[:2] + line[3:]
            start = _question_start(line, last_major_number, current_part, table_label=table_label)
            if start is None and table_label:
                subpart_row = _TABLE_SUBPART_ROW.match(raw_line.lstrip())
                misread_b = _TABLE_OCR_SECOND_SUBPART.match(raw_line.lstrip())
                if marks_columns and current_part == "B" and current_subpart == "a" and misread_b and misread_b.group(1) == current_number:
                    # Confirm the same major number and preceding subpart before treating OCR's `(6)` as `(b)`.
                    start = _QuestionStart(misread_b.group(1), "b", misread_b.group(2))
                elif current_part == "B" and last_major_number and subpart_row:
                    start = _QuestionStart(last_major_number, subpart_row.group(1).lower(), subpart_row.group(2))
                elif table_marks is not None and current_part == "B" and re.fullmatch(r"\d{1,3}", line):
                    start = _QuestionStart(line, None, "")
            if start and page_in_table and (
                int(start.number.split(".", 1)[0]) == 0
                or (current_part == "A" and decimal_quiz_labels and "." not in start.number)
            ):
                start = None
            if start:
                flush_question()
                current_number = start.number
                current_subpart = start.subpart
                question_page = current_page
                question_assessment = current_assessment
                question_in_table = page_in_table
                last_major_number = start.number.split(".", 1)[0]
                cleaned, marks = _clean_prompt_line(start.remainder, table_layout=page_in_table)
                if cleaned:
                    current_lines.append(cleaned)
                current_marks = table_marks if page_in_table else marks
                if table_marks is not None and question_assessment == "see":
                    see_table_marks.append(table_marks)
                continue
            if current_number is None:
                continue
            cleaned, marks = _clean_prompt_line(line, table_layout=page_in_table)
            if cleaned:
                current_lines.append(cleaned)
            if marks is not None:
                current_marks = marks
            if table_marks is not None and question_assessment == "see" and question_page == current_page:
                see_table_marks.append(table_marks)
    flush_question()

    if records:
        return records[:1000]
    return _parse_paragraph_fallback(question_pages, part_a_is_quiz=part_a_is_quiz)


def _parse_paragraph_fallback(
    pages: list[tuple[int | None, str, str | None]], *, part_a_is_quiz: bool = False,
) -> list[ParsedQuestion]:
    """Recover unnumbered prompts only from pages accepted by the paper state machine."""
    records: list[ParsedQuestion] = []
    current_part: str | None = None
    paragraphs = (
        (page, assessment, paragraph)
        for page, text, assessment in pages
        for paragraph in re.split(r"\n\s*\n", text)
    )
    for page, assessment, paragraph in paragraphs:
        lines = [
            re.sub(r"\s+", " ", line).strip()
            for line in paragraph.splitlines()
            if line.strip() and not _PAPER_METADATA.match(line) and not _ASSESSMENT_PAGE_DECORATION.match(line)
        ]
        if not lines:
            continue
        part = _part_from_line(lines[0])
        if part:
            current_part = part
            lines = lines[1:]
        prompt = " ".join(lines)
        if len(prompt) >= 5 and re.search(r"[A-Za-z]", prompt):
            records.append(
                ParsedQuestion(
                    prompt[:20_000],
                    current_part,
                    "quiz" if current_part == "A" and part_a_is_quiz else "main",
                    source_page=page,
                    assessment_type=assessment,
                )
            )
    return records[:1000]


def parse_questions(text: str) -> list[str]:
    """Return prompt strings for callers using the legacy question-parser contract."""
    return [record.prompt for record in parse_question_records(text)]
