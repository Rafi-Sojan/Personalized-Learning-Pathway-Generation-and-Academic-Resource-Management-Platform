"""Shared boundaries for digital, manually transcribed and OCR exam text."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ml.preprocessing.question_parser import ParsedQuestion

# A row can wrap before the marks. Never discard a vertical bar inside algebra or code.
_PIPE_LABEL = re.compile(
    r"^[|_\s]*([1-9]\d?(?:\.\d{1,2}|[a-h])?)[.)]?\s*\|\s*(?=\S)", re.I
)
_PIPE_GRADE = re.compile(
    r"\s*\|\s*(0?[1-9]|1\d|20)\s*\|\s*L?0?[1-6]\s*\|\s*(?:CO)?0?[1-6]\s*\|?\s*$", re.I
)
_END = re.compile(
    r"\s+(?:BT\s*[-–:]\s*Bloom|Marks\s+Distribution\b|Course Outcomes?\s*[:(]|"
    r"Maximum\s+Marks\s*(?:Duration|:)|Staff\s*:\s*[A-Z]{2,5}/|Particulars\s+CO\s*1\s+CO\s*2|"
    r"Academic year\s*[:.-]?\s*20\d\d|(?:\w{2,10}\s+)?USN\s*[:(]|"
    r"Page\s+\d+\s+of\s+\d+|Instructions to candidates\s*:|"
    r"(?:Sl\.?\s*No\.?\s+)?Questions?\s+M\s+(?:BT|CO)\b|"
    r"Ans(?:wer)?\s*:|Solution\s*:|Scheme\s*(?:&|and)\s*Solutions?\b)",
    re.I,
)
_NOT_QUESTION = re.compile(
    r"^(?:Instructions?\s*:\s*Answer\b|Scheme\s+Definitions\b|Ans(?:wer)?\s*:|Solutions?\s*:|Final answer\s*:|(?:Scheme|Solutions?)\s+(?:with|and|&)\s+"
    r"(?:Scheme|Solutions?)\b|Timely submission of the question paper|No handwritten data or diagrams|"
    r"(?:Answer|Attempt)\s+(?:all|any|five)\b.{0,70}\b(?:part|questions?)\b|"
    r"Marks Distribution\b|Academic year\s*[:.-]?\s*20\d\d|Maximum marks\s*:|"
    r"(?:[0-9., ]+\s*)?(?:Quiz|Test|Part [AB])\s*$)",
    re.I,
)
_VISUAL = re.compile(
    r"\b(?:fig(?:ure)?\.?\s*\d|shown (?:below|above|in)|(?:circuit|diagram|table|figure) (?:below|above)|"
    r"(?:following|given|above)\s+(?:circuit|diagram|table|data|matrix|network|graph)|"
    r"(?:this|the above) (?:scenario|case study)|matrix\b|eigenvectors?\b|eigenvalues?\b)|"
    r"[√∫∑∂∇]|[𝑎-𝑧𝐴-𝑍]\d|\[(?:\s*[-−]?\d+){3,}\s*\]",
    re.I,
)


def normalize_ocr_row(line: str) -> str:
    """Convert explicit OCR label and grade cells to unambiguous parser tokens."""
    start = _PIPE_LABEL.match(line)
    if start:
        label = start[1]
        line = label + (" " if "." in label else ". ") + line[start.end() :]
    return _PIPE_GRADE.sub(r" [\1 marks]", line)


def review_rows(rows: list[ParsedQuestion]) -> list[ParsedQuestion]:
    """Trim known non-question tails and flag text which cannot safely stand alone."""
    output = []
    for row in rows:
        body = re.sub(r"^_*\|\s+", "", row.prompt.strip())
        compact = re.sub(r"\s+", "", body[:130]).lower()
        if re.match(
            r"(?:nd\d.*labcomponents?\(compulsory|handbookofphysics|(?:quiz|test)-?\d?maximummarks)",
            compact,
        ):
            continue
        body = re.sub(
            r"\s+\|\s*0?[1-9]\s*\|\s*[a-h1-6]\]\s*[1-6]\s+", " ", body, flags=re.I
        )
        if _NOT_QUESTION.match(body) or re.search(r"\bFinal Answer\s*:", body, re.I):
            continue
        if re.match(
            r"^answer(?:five|all|any).*questionsfrompart",
            re.sub(r"\s+", "", body[:110]).lower(),
        ):
            continue
        cut = _END.search(body)
        if cut:
            body = body[: cut.start()].rstrip()
        if len(body) < 4 or not re.search(r"[a-zA-Z]", body):
            continue
        if re.search(
            r"\b(?:scheme\s+(?:and|&)\s+solutions?|marks?\s+each\s+for|each\s+correct\s+answer)\b",
            body,
            re.I,
        ):
            continue
        visual = bool(_VISUAL.search(body))
        dubious = (
            len(body) > 680
            or body.count("|") >= 2
            or len(body) < 12
            or bool(
                re.search(
                    r"(?:\b[\dIl]\s+){6,}|[a-z]~[a-z]|[a-z]1[a-z]|\b\d{1,2}\s+(?:Explain|Compare|Derive|Draw|Write)\b|(?:\d+\s*marks?\s*,?\s*\w+\s*(?:explanation|diagram))|\b(?:CO|L)\d\s+(?:CO|L)\d|^\W*(?:[a-z]{1,2}\s+){4}|\b(?:[a-z]{1,2} ){5,}",
                    body,
                )
            )
            or bool(
                re.search(
                    r"(?:^|\s)[|_]*\d+[a-h]?\s*\|\s*[A-Za-z]{3,}|\bL[1-6]\s+CO\s*\d|\ufffd",
                    body,
                )
            )
        )
        output.append(
            replace(
                row,
                prompt=body,
                source_visual_required=visual or row.source_visual_required,
                source_extraction_partial=row.source_extraction_partial
                or visual
                or dubious,
            )
        )
    return output
