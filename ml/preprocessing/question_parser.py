"""Parse question papers without mixing answer schemes or administrative text into questions."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass
from statistics import median

from ml.preprocessing.exam_quality import normalize_ocr_row, review_rows


_PAGE_MARKER = re.compile(r"^\s*\[\[PAGE\s+(\d+)\]\]\s*$", re.IGNORECASE)
_PART_HEADER = re.compile(r"\bPART\s*[-:–—]?\s*([A-D])\b", re.IGNORECASE)
_SOLUTION_PAGE_HEADING = re.compile(
    r"^\s*(?:CIE\s*[-:–—]?\s*(?:I{1,3}|\d+)\s*[-:–—]?\s+)?"
    r"(?:scheme\s*(?:and|&)\s*solutions?|scheme\s+of\s+evaluation|"
    r"model\s+answers?|answer\s+keys?|solutions?\s+and\s+scheme|"
    r"(?:question\s+paper\s+)?scrutiny\s+(?:report|form|checklist))\b",
    re.IGNORECASE | re.MULTILINE,
)
_SOLUTION_MASTHEAD = re.compile(
    r"^(?:.{0,60}\b)?(?:CIE|TEST|SEE)\s*[-:–—]?\s*(?:I{1,3}|[1-3])?\s*"
    r"[-:–—(\s]*(?:scheme\s*(?:and|&)\s*solutions?|solutions?)\)?\s*$",
    re.I,
)
_SCHEME_TITLE = re.compile(
    r"^(?:improvement\s+)?(?:CIE|TEST|SEE)(?:\s*[-–—]?\s*(?:I{1,3}|[1-3]))?\s*[-:–—]\s*"
    r"scheme(?:\s*\(open\s+book\))?$",
    re.I | re.MULTILINE,
)
_SCRUTINY_MASTHEAD = re.compile(
    r"^(?:scrutiny\s*(?:and|&)\s*evaluation\s+of\s+(?:(?:cie|see)\s+)?question\s+paper|"
    r"question\s+paper\s+scrutiny\s+(?:report|form|checklist)|to be filled by the scrutinizer)\s*[:.]?$",
    re.I,
)
_SCRUTINY_CHECKS = (
    re.compile(r"\bthe question paper adequately covers the prescribed syllabus contents\b", re.I),
    re.compile(r"\bthe question paper is in line with the recommended pattern\b", re.I),
    re.compile(r"\bthe question paper is designed to align with the revised bloom", re.I),
)
_QUESTION_PAPER_HEADER = re.compile(r"\b(?:CIE\s*[-:–—]?\s*(?:I{1,3}|\d+)\s*:\s*)?QUESTION\s+PAPER\b", re.IGNORECASE)
_SEE_TITLE = (
    r"(?:semester\s+end\s+examinations?|B\.?\s*E\.?\s+"
    r"(?:(?:regular\s*/\s*supplementary|regular|supplementary)\s+)?examinations?)"
)
_SEE_HEADER = re.compile(rf"\b{_SEE_TITLE}\b", re.IGNORECASE)
_DATED_SEE_HEADER = re.compile(
    r"\b(?:regular(?:\s*/\s*supplementary)?|supplementary)\s+examinations?\b"
    r"[^\n\d]{1,32}20\d{2}\b",
    re.I,
)
_CIE_HEADER = re.compile(r"\bCIE\s*[-:–—]?\s*(?P<number>I{1,3}|\d+)\b", re.IGNORECASE)
_TEST_QUIZ_HEADER = re.compile(
    r"^[ \t]*(?:CIE[ \t]*[-:–—]?[ \t]*(?P<number>I{1,3}|\d+)\b[ \t]*[-:–—]?|Improvement\b)"
    r"[ \t]*Test[ \t]+(?:and|&)[ \t]+Quiz[ \t]+Paper[ \t]*$", re.I | re.M,
)
_QUIZ_ANSWER = re.compile(r"^[ \t]*Ans(?:wer)?[ \t]*:[ \t]*([^\n]*)$", re.I | re.M)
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
_NUMBERED_ADMIN_INSTRUCTION = re.compile(
    r"^(?:\d{1,2}[.)]\s*)?(?:allowed materials\s*:|no sharing\s*:|electronic devices\s*:|"
    r"handwritten,? printed notes\b|answer\s+(?:all|any|five)\b.*\b(?:part|questions?)\b)", re.I,
)
_QUESTION_AREA_STOP = re.compile(
    r"^\s*(?:(?P<footer>COURSE\s+OUTCOMES?|BT\s+LEVELS?\s+L1\s+L2\s+L3)|"
    r"CO\s*-?\s*PO\s+MAPPING|BLOOM'?S?\s+TAXONOMY|"
    r"RUBRIC\s+FOR|SCHEME\s*(?:AND|&)\s*SOLUTIONS?)\b",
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
_OCR_OPTION_SEPARATOR = re.compile(r"^OR\s*[|.,:;=\-]*$", re.I)
_ORPHAN_OPTION = re.compile(
    r"^(?:[.,'‘]?\s*([a-h])(?:[.)]|\s|_+)+[\s|]*)?(?P<prompt>"
    r"(?:design|implement|discuss|describe|define|explain|calculate|find|draw|compare|write|list|prove|what)\b.+)$",
    re.I,
)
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
_TABLE_PAIR = re.compile(r" {3,}(\d{1,2}) {2,}([1-6]) *$")
_CIE_LABEL = re.compile(r"^ {0,8}([1-9]\d?|[Il])(?:\.([1-9]\d?)|\(?([a-h])\)?|(\(6\)))?(?: {2,}|$)")
_GRADING_HEADER = re.compile(r"\bM +BT +CO\b", re.I)
_ROW_OPENING = re.compile(
    r"^ {4,}(?:Determine|Find|Explain|Calculate|Evaluate|Prove|Use|Show|Obtain|Describe|Solve)\b.{10,}"
)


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
    source_label_inferred: bool = False
    source_extraction_partial: bool = False
    source_visual_required: bool = False
    source_box: tuple[float, float, float, float] | None = None


@dataclass(frozen=True)
class _QuestionStart:
    """Internal representation of a printed question-number token."""

    number: str | None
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
    cie_match = _TEST_QUIZ_HEADER.search(page_text) if has_parts else None
    if cie_match and not cie_match.group("number"):
        return "cie:improvement"
    if cie_match is None and question_header:
        cie_match = _CIE_HEADER.search(page_text)
    if cie_match is None and has_course_table:
        cie_match = _CIE_TABLE_HEADER.search(page_text)
    if cie_match:
        printed_number = cie_match.group("number").upper()
        normalized_number = {"I": "1", "II": "2", "III": "3"}.get(printed_number, printed_number)
        return f"cie:{normalized_number}"
    if has_parts and (_SEE_HEADER.search(page_text) or _DATED_SEE_HEADER.search("\n".join(page_text.splitlines()[:14]))):
        return "see"
    if has_course_table and _CIE_IMPROVEMENT_HEADER.search(page_text):
        return "cie:improvement"
    if question_header:
        return "question-paper"
    return None


def _has_solution_page_heading(page_text: str) -> bool:
    """Recognize solution mastheads and administrative review forms from printed evidence."""
    lines = [" ".join(line.split()) for line in page_text.splitlines() if line.strip()]
    # Some packets repeat the numbered scrutiny checklist before the heading in
    # extraction order. Multiple distinctive statements identify the form.
    first_block = " ".join(lines[:40])
    if re.search(r"\brubrics?\s+points\b", first_block, re.I) and re.search(
        r"timely submission|signature of hod|no handwritten data|scrutini[sz]er", first_block,re.I
    ):
        return True
    if re.search(r"(?im)^\s*(?:solutions? with scheme|solutions? with marks split[- ]?up|scheme of solutions?)\b",page_text[:900]):
        return True
    if len(re.findall(r"(?im)^\s*(?:\d+[.)]?\s*)?solution\s*:",page_text)) >= 2:
        return True
    if sum(bool(check.search(first_block)) for check in _SCRUTINY_CHECKS) >= 2:
        return True
    if (any(re.fullmatch(r"to be filled by the scrutinizer\s*:?", line, re.I) for line in lines[:40])
            and re.search(r"\brubrics\s+points\b", first_block, re.I)):
        return True
    heading_lines = []
    for line in lines[:18]:
        # A Part can immediately precede the heading on an answer sheet.
        # A numbered prompt prevents a later prose mention from excluding it.
        if re.match(r"^(?:Q(?:UESTION)?\s*)?\d{1,3}(?:\s*[.):]|\s+[A-Za-z])", line, re.I):
            break
        if (_SOLUTION_PAGE_HEADING.match(line) or _SOLUTION_MASTHEAD.fullmatch(line)
                or _SCRUTINY_MASTHEAD.fullmatch(line)):
            return True
        heading_lines.append(line)
    # Some PDFs emit the assessment, colon, and scheme title on separate lines.
    return bool(_SCHEME_TITLE.search("\n".join(heading_lines)))


def _quiz_signature(page: str) -> tuple[str, dict[str, list[str]]]:
    """Identify the dated course and numbered stems even when the key wraps differently."""
    header = re.search(r"\bcourse\b.{1,180}?\bdate\s*:.{1,40}?\b20\d{2}\b", " ".join(page.casefold().split()))
    if header is None:
        return "", {}
    stems = {}
    for line in page.casefold().splitlines():
        if match := re.match(r"^\s*(\d{1,2})[.)]?\s+([a-z].*)$", line):
            words = re.findall(r"\w+", match[2])
            if len(words) >= 6:
                stems[match[1]] = words[:6]
    return header[0], stems


def _is_answered_quiz_copy(page: str, original: str) -> bool:
    """Require multiple filled answers and corroborating text from the closed paper."""
    if not _TEST_QUIZ_HEADER.search(page) or not re.search(r"\bdate\s*:[^\n]*\b20\d{2}\b", page, re.I):
        return False
    filled = sum(any(char.isalnum() for char in answer) for answer in _QUIZ_ANSWER.findall(page))
    if filled < 2:
        return False
    if _QUIZ_ANSWER.sub("", page).casefold().split() == _QUIZ_ANSWER.sub("", original).casefold().split():
        return True
    # A worked copy may change instructions or BT cells and continue across pages.
    # Three independently answered prompts must agree with the same dated course.
    if filled < 3 or not _TEST_QUIZ_HEADER.search(original):
        return False
    header, stems = _quiz_signature(page)
    prior_header, prior_stems = _quiz_signature(original)
    return bool(header and header == prior_header and len(stems) >= 3
                and all(prior_stems.get(number) == words for number, words in stems.items()))


def _is_worked_copy(page: str, original: str) -> bool:
    """Recognize a worked answer sheet reusing the closed paper's dated masthead and prompt."""
    if "?" in page:
        return False
    candidate = " ".join(page.lower().split())
    original_text = " ".join(original.lower().split())
    header, separator, _ = candidate.partition("answer all questions")
    original_header, original_separator, original_body = original_text.partition("answer all questions")
    if (not separator or not original_separator or header != original_header or "course" not in header
            or not re.search(r"\bdate\s*:[^:]{0,32}\b20\d{2}\b", header)):
        return False

    # Require independent numbered worked calculations and itemized grading lines.
    worked_numbers = re.findall(
        r"^[ \t]*([1-9]\d{0,2})[.)]?[ \t]+[^\n]{1,180}?=[ \t]*[\d.,]+[ \t]*[+*/×÷-][ \t]*[\d.,]+[ \t]*=[ \t]*\d",
        page, re.M,
    )
    if len(set(worked_numbers)) < 2:
        return False
    if sum(len(re.findall(r"\b\d{1,2}[ \t]*m\b", line, re.I)) >= 2 for line in page.splitlines()) < 2:
        return False
    # A labelled instruction must also be repeated verbatim, up through its colon.
    for line in page.lower().splitlines():
        prompt, colon, _ = " ".join(line.split()).partition(":")
        if (colon and len(prompt.split()) >= 7 and re.match(r"^(?:\d{1,3}|[a-h])[.)] ", prompt)
                and f" {prompt}: " in f" {original_body} "):
            return True
    return False


def _part_from_line(line: str) -> str | None:
    """Read a structural Part heading without reacting to prose that merely mentions a part."""
    match = _PART_HEADER.search(line)
    if match and (match.start() == 0 or re.match(r"^(?:SL|Q)\.?\s*NO\b", line, re.I)):
        return match.group(1).upper()
    return None


def _question_start(
    line: str, last_number: str | None, current_part: str | None, *, table_label: bool = False,
    decimal_label: bool = False, previous_subpart: str | None = None,
) -> _QuestionStart | None:
    """Recognize RVCE table numbering, decimal quiz items, and continued subparts."""
    if re.match(r"^(?:\d{1,3}\.){3}\d{1,3}\b", line):
        # Dotted addresses in a routing table belong to the enclosing prompt.
        return None
    if (table_label or decimal_label) and current_part == "A" and re.fullmatch(r"\d{1,3}\.\d{1,3}", line):
        return _QuestionStart(line, None, "")
    if table_label and last_number and current_part == "B" and re.fullmatch(r"[a-hA-H]", line):
        return _QuestionStart(last_number, line.lower(), "")
    patterns: tuple[tuple[re.Pattern[str], str], ...] = (
        (re.compile(r"^\s*(?:\d{1,3}\s+)?(\d{1,3}\.\d{1,3})\s+(.+)$"), "decimal"),
        (re.compile(r"^\s*(\d{1,3})\s*\.\s*([a-h])(?:\s+|[.)]\s*|$)(.*)$", re.IGNORECASE), "subpart"),
        (re.compile(r"^\s*(\d{1,3})\s*\.?\s*\(([a-h])\)\s*(.*)$", re.IGNORECASE), "subpart"),
        (re.compile(r"^\s*(\d{1,3})([a-h])(?:\s+|[.)]\s*|$)(.*)$", re.IGNORECASE), "subpart"),
        (re.compile(r"^\s*(\d{1,3})\s+([a-h])[.)]?\s+(.+)$", re.IGNORECASE), "subpart"),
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
    continued = re.match(r"^\s*(?:\(([a-h])\)|([a-h])[.)])\s+(.+)$", line, re.I)
    if continued and last_number and current_part == "B":
        letter = (continued.group(1) or continued.group(2)).lower()
        if table_label or (previous_subpart is not None and ord(letter) == ord(previous_subpart) + 1):
            return _QuestionStart(last_number, letter, continued.group(3).strip())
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
    if table_layout or re.fullmatch(r"0\s*x\s*(?:[0-9a-f]{2}\s+){3,}[0-9a-f]{2}", compact, re.I):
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


def _table_marks_columns(
    page_lines: list[str], page_width: int, *, cie: bool = False,
) -> tuple[float, float, float] | None:
    """Locate repeated M/BT/CO columns before interpreting trailing numeric text as marks."""
    matches = [
        match
        for line in page_lines
        if (match := _TABLE_MARKS.search(line)) and match.start(1) >= page_width * 0.35
    ]
    if len(matches) < 3:
        return None
    center = median(match.start(1) for match in matches)
    if cie:
        # A second, stretched block can outnumber the aligned rows. Anchor on
        # three identical leading triplets only if they form a unique mode.
        locations = [(match.start(1), match.start(2), match.start(3)) for match in matches]
        modes = Counter(locations).most_common(2)
        if (len(modes) == 2 and modes[0][1] > modes[1][1] and locations[:3] == [modes[0][0]] * 3
                and center - locations[0][2] > page_width * 0.08):
            return locations[0]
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


def _wrapped_cie_mark(
    lines: list[str], first: int, stop: int, columns: tuple[float, float, float],
) -> float | None:
    """Read a single grading triplet beside the first wrapped line between two row labels."""
    if first + 1 >= stop or not re.search(r"[A-Za-z]$", lines[first].rstrip()):
        return None
    continuation = lines[first + 1]
    indent = len(continuation) - len(continuation.lstrip())
    label_indent = len(lines[first]) - len(lines[first].lstrip())
    if indent < label_indent + 2 or not re.match(r"[a-z]{2}", continuation.lstrip()):
        return None
    match = _TABLE_MARKS.search(continuation)
    margin = min(columns[1] - columns[0], columns[2] - columns[1]) / 2
    if match is None or any(abs(match.start(i) - x) >= margin for i, x in enumerate(columns, 1)):
        return None
    if any(_TABLE_MARKS.search(line) or _IGNORED_SEPARATOR.fullmatch(line) for line in lines[first + 2:stop]):
        return None
    return float(match.group(1))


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


def _aligned_grade(line: str, columns: tuple[float, float, float]) -> re.Match[str] | None:
    """Require an M digit and an independently aligned BT or CO cell in a skewed table."""
    match = _TABLE_MARKS.search(line) or _TABLE_PAIR.search(line)
    m, bt, co = columns
    margin = min(bt - m, co - bt) / 2
    if not match or abs(match.start(1) - m) >= margin:
        return None
    if len(match.groups()) == 3:
        return match if abs(match.start(2) - bt) < margin and abs(match.start(3) - co) < margin else None
    return match if min(abs(match.start(2) - x) for x in (bt, co)) < margin else None


def _recover_stretched_columns(
    lines: list[str], first: int, stop: int, labels: list[int], columns: tuple[float, float, float],
    grades: dict[int, float],
) -> None:
    """Accept repeated right-shifted triplets with the printed header and stable inter-cell distances."""
    header = next((match for line in lines[first:labels[0]] if (match := _GRADING_HEADER.search(line))), None)
    if not header:
        return
    m, bt, co = columns
    if min(bt - m, co - bt) < 4:
        return
    supported = []
    for left, right in zip(labels, [*labels[1:], stop]):
        cells = [(i, match) for i in range(left, right) if (match := _TABLE_MARKS.search(lines[i]))]
        if len(cells) != 1 or left in grades:
            continue
        i, match = cells[0]
        if (match.start(1) > co and abs(match.start(1) - header.start()) <= (co - m) * 2.5
                and abs(match.start(2) - match.start(1) - (bt - m)) <= 2
                and abs(match.start(3) - match.start(2) - (co - bt)) <= 2
                and match.start(1) - match.start() >= 8):
            supported.append((left, i, match))
    if len(supported) >= 3:
        for left, i, match in supported:
            grades[left] = float(match[1])
            lines[i] = lines[i][:match.start()]


def _recover_cie_section(
    lines: list[str], first: int, part: str, columns: tuple[float, float, float],
    grades: dict[int, float], inferred: dict[int, str],
) -> None:
    """Associate displaced cells within one section, recording inferred labels separately."""
    stop = first
    labels: dict[int, tuple[int, str]] = {}
    scored: dict[int, re.Match[str]] = {}
    while stop < len(lines):
        line = lines[stop]
        if _part_from_line(line.strip()) or _TABLE_FOOTER.match(line) or _QUESTION_AREA_STOP.match(line):
            break
        if _IGNORED_SEPARATOR.fullmatch(line):
            return
        label = _CIE_LABEL.match(line)
        if label and (part == "A") == bool(label[2]):
            number = 1 if label[1] in {"I", "l"} else int(label[1])
            labels[stop] = number, "b" if label[4] else label[3] or ""
        elif part == "B" and re.match(r"^ {0,8}(?:\d|[a-h][.)]? {2,})", line):
            # An unfamiliar label or continuation makes the numbering ambiguous.
            return
        if grade := _aligned_grade(line, columns):
            scored[stop] = grade
        stop += 1
    if len(labels) < 3:
        return

    # A slanted scan can put the right side of several rows one line above
    # their left labels. Require evidence at the first row to distinguish
    # this from a table that puts each grade below the preceding prompt.
    indices = list(labels)
    shifted = [i for i in labels if i - 1 in scored and i - 1 not in labels and i not in scored
               and len(lines[i - 1]) - len(lines[i - 1].lstrip()) >= columns[0] * .35
               and not _TABLE_MARKS.search(lines[i])]
    leading = indices[0] in shifted or _aligned_single_mark(lines[indices[0]], columns, int(columns[2]))
    if leading and len(shifted) >= 2:
        for i in shifted:
            grade = scored.pop(i - 1)
            grades[i] = float(grade[1])
            lines[i - 1] = lines[i - 1][:grade.start()]
    if part == "A":
        return
    _recover_stretched_columns(lines, first, stop, indices, columns, grades)
    majors = list(dict.fromkeys(number for number, _ in labels.values()))
    if len(majors) < 3 or list(labels.values()) != sorted(set(labels.values())):
        return
    for pos, right in enumerate(indices):
        number, subpart = labels[right]
        left = indices[pos - 1] if pos else first - 1
        prior = labels[left][0] if pos else 0
        if number != prior + 2 or subpart not in {"", "a"} or (right not in grades and right not in scored):
            continue
        if left >= first and left not in grades and left not in scored:
            continue
        candidates = [i for i in range(left + 1, right) if i in scored]
        if len(candidates) != 1:
            continue
        i = candidates[0]
        grade = scored[i]
        prompt = i if _ROW_OPENING.match(lines[i][:grade.start()]) else i + 1
        if prompt >= right or not _ROW_OPENING.match(lines[prompt]) or (prompt != i and i != first):
            continue
        inferred[prompt] = str(prior + 1)
        grades[prompt] = float(grade[1])
        lines[i] = lines[i][:grade.start()]

    # A distinct CO on the last labelled sibling and a complete new grading
    # row before a printed footer can delimit an otherwise merged final prompt.
    last = indices[-1]
    number, sibling = labels[last]
    if (stop == len(lines) or not _TABLE_FOOTER.match(lines[stop]) or sibling != "b"
            or labels[indices[-2]] != (number, "a") or majors != list(range(majors[0], number + 1))
            or last + 2 >= stop or last in grades or last in scored):
        return
    outcome = _TABLE_SINGLE_MARK.search(lines[last])
    final_grade = scored.get(last + 1)
    if (not outcome or abs(outcome.start(1) - columns[2]) > 1 or not final_grade or len(final_grade.groups()) != 3
            or final_grade[3] == outcome[1] or not re.match(r"^ {4,}[A-Za-z].{20,}", lines[last + 1][:final_grade.start()])
            or not re.match(r"^ {4,}[a-z]{2}", lines[last + 2])
            or any(_TABLE_MARKS.search(line) for line in lines[last + 2:stop])):
        return
    lines[last] = lines[last][:outcome.start()]
    inferred[last + 1] = str(number + 1)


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
    label_inferred = False
    see_table_marks: list[float] = []
    current_page: int | None = None
    question_page: int | None = None
    question_assessment: str | None = None
    question_in_table = False
    last_major_number: str | None = None
    current_paper_identity: str | None = None
    cie_title_page = ""
    ended_with_footer = False
    in_solution_pages = False
    explicit_quiz = False
    awaiting_part_after_instructions = False
    decimal_quiz_labels = False
    waiting_for_option_number = False

    def flush_question() -> None:
        """Append one normalized question when the active buffer contains a real prompt."""
        nonlocal current_lines, current_marks, current_number, current_subpart, question_page, question_assessment
        nonlocal label_inferred
        prompt = re.sub(r"\s+", " ", " ".join(current_lines)).strip(" \t-:")
        if question_in_table and question_assessment == "see":
            # A printed SEE row has one M/BT/CO triplet. Extra triplets can
            # belong to a neighboring row displaced by the text layer.
            anchored_agreement = current_marks is not None and set(see_table_marks) == {current_marks}
            current_marks = see_table_marks[0] if len(see_table_marks) == 1 or anchored_agreement else None
        if len(prompt) >= 4 and re.search(r"[A-Za-z]", prompt):
            kind = "quiz" if explicit_quiz or (current_part == "A" and part_a_is_quiz) else "main"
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
                    source_label_inferred=label_inferred,
                    source_extraction_partial=label_inferred or (waiting_for_option_number and current_number is None),
                )
            )
        current_lines = []
        current_marks = None
        label_inferred = False
        see_table_marks.clear()
        current_number = None
        current_subpart = None
        question_page = None
        question_assessment = None

    for page_number, page_text in _split_pages(text.strip()):
        has_solution_header = _has_solution_page_heading(page_text)
        paper_identity = _question_paper_identity(page_text)
        has_question_header = paper_identity is not None
        paired = ended_with_footer and cie_title_page and paper_identity == current_paper_identity
        ended_with_footer = False
        if paired and _is_answered_quiz_copy(page_text, cie_title_page):
            # The answer key can continue without a masthead until the next paper.
            has_solution_header = True
        elif paired and _is_worked_copy(page_text, cie_title_page):
            # Exclude the corroborated page only. Later papers need no special restart.
            continue
        if has_solution_header:
            flush_question()
            cie_title_page = ""
            in_solution_pages = True
            waiting_for_option_number = False
            continue
        if has_question_header:
            cie_title_page = page_text if paper_identity and paper_identity.startswith("cie:") else ""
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
                explicit_quiz = False
                last_major_number = None
                awaiting_part_after_instructions = False
                decimal_quiz_labels = False
                waiting_for_option_number = False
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
        marks_columns = _table_marks_columns(page_lines, page_width, cie=current_assessment == "test") if page_in_table else None
        grades: dict[int, float] = {}
        inferred: dict[int, str] = {}
        label_index: int | None = None
        for line_index, raw_line in enumerate(page_lines):
            table_marks = grades.get(line_index)
            if page_in_table:
                if _TABLE_FOOTER.match(raw_line):
                    flush_question()
                    break
                marks_match = _TABLE_MARKS.search(raw_line)
                if marks_match is None and marks_columns and current_assessment == "see":
                    # A short differential may follow the grading columns in PDF reading order.
                    stem, _, tail = raw_line.rpartition(" ")
                    if re.fullmatch(r"d[A-Za-z]", tail):
                        grade = _aligned_grade(stem, marks_columns)
                        if grade and len(grade.groups()) == 3:
                            raw_line = stem[:grade.start()] + " " + tail
                            table_marks = float(grade[1])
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
            if page_number in plain_pages:
                line = normalize_ocr_row(line)
            if _TABLE_FOOTER.match(line):
                flush_question()
                ended_with_footer = True
                break
            if re.fullmatch(r"(?:improvement\s+)?(?:quiz|test)(?:\s*[-–:]?\s*(?:i{1,3}|[123]))?",line,re.I):
                flush_question()
                explicit_quiz = "quiz" in line.lower()
                current_part = None
                last_major_number = None
                awaiting_part_after_instructions = False
                continue
            if stop := _QUESTION_AREA_STOP.match(line):
                ended_with_footer = bool(stop.group("footer"))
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
                label_index = None
                explicit_quiz = bool(re.search(r"\bquiz\b", line, re.I))
                current_part = part
                # A standalone `a` through `h` is only meaningful after a
                # major number in this same printed section. Do not carry a
                # Part A number into a fresh Part B section.
                last_major_number = None
                awaiting_part_after_instructions = False
                waiting_for_option_number = False
                if part == "A":
                    label_count = 0
                    for following in page_lines[line_index + 1:]:
                        if _part_from_line(following.strip()) or _TABLE_FOOTER.match(following):
                            break
                        if _TABLE_DECIMAL_ROW.match(following.lstrip()) or re.fullmatch(r"\d{1,3}\.\d{1,3}", following.strip()):
                            label_count += 1
                        if label_count >= 2:
                            break
                    decimal_quiz_labels = part_label is not None or label_count >= 2
                if marks_columns and part == "B":
                    _rejoin_detached_table_subparts(page_lines, page_width, marks_columns[0], line_index)
                if marks_columns and current_assessment == "test" and part in {"A", "B"}:
                    _recover_cie_section(page_lines, line_index + 1, part, marks_columns, grades, inferred)
                if part_label:
                    current_number = part_label.group(1)
                    question_page = current_page
                    question_assessment = current_assessment
                    question_in_table = page_in_table
                continue
            if awaiting_part_after_instructions:
                continue
            if current_part is None and _NUMBERED_ADMIN_INSTRUCTION.match(line):
                continue
            if _ASSESSMENT_PAGE_DECORATION.match(line):
                continue
            if _PAPER_METADATA.match(line) or re.search(r"\bSemester\s*:\s*", line, re.IGNORECASE):
                continue
            if page_number in plain_pages and current_part == "B" and _OCR_OPTION_SEPARATOR.fullmatch(line):
                # The next printed option may have lost its major number in OCR.
                flush_question()
                last_major_number = None
                waiting_for_option_number = True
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
            start = _question_start(line, last_major_number, current_part, table_label=table_label,
                                    decimal_label=decimal_quiz_labels,
                                    # Without coordinates, a completed mark is evidence that a
                                    # punctuated letter starts a new row instead of an inner list.
                                    previous_subpart=current_subpart if not page_in_table and current_marks is not None else None)
            if line_index in inferred:
                start = _QuestionStart(inferred[line_index], None, line)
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
            if waiting_for_option_number and start is None:
                option = _ORPHAN_OPTION.fullmatch(line)
                if option and (not current_lines or option[1]):
                    start = _QuestionStart(None, option[1].lower() if option[1] else None, option["prompt"])
            if start and start.number is not None and (
                int(start.number.split(".", 1)[0]) == 0
                or (page_in_table and current_part == "A" and decimal_quiz_labels and "." not in start.number)
                or (page_in_table and marks_columns is not None and current_number is not None
                    and not table_label and table_marks is None and not start.subpart)
            ):
                start = None
            if start:
                if (table_label and start.number and current_number and current_marks is None and label_index is not None
                        and marks_columns and current_assessment == "test" and current_part in {"A", "B"}):
                    current_marks = _wrapped_cie_mark(page_lines, label_index, line_index, marks_columns)
                flush_question()
                label_inferred = line_index in inferred
                label_index = line_index if table_label and start.remainder else None
                current_number = start.number
                current_subpart = start.subpart
                question_page = current_page
                question_assessment = current_assessment
                question_in_table = page_in_table
                if start.number is not None:
                    last_major_number = start.number.split(".", 1)[0]
                    waiting_for_option_number = False
                cleaned, marks = _clean_prompt_line(start.remainder, table_layout=page_in_table)
                if cleaned:
                    current_lines.append(cleaned)
                current_marks = table_marks if page_in_table else marks
                if table_marks is not None and question_assessment == "see":
                    see_table_marks.append(table_marks)
                continue
            if current_number is None and not current_lines:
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
        return review_rows(records)[:1000]
    return review_rows(_parse_paragraph_fallback(question_pages, part_a_is_quiz=part_a_is_quiz))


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
            if line.strip() and not _NUMBERED_ADMIN_INSTRUCTION.match(line)
            and not _PAPER_METADATA.match(line) and not _ASSESSMENT_PAGE_DECORATION.match(line)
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
