"""Regression cases for RVCE table, answer and question boundaries."""

from io import BytesIO

import pytest
from pypdf import PdfReader

from ml.preprocessing.exam_pdf import mark_exam_page, select_question_paper_extraction
from ml.preprocessing.question_parser import parse_question_records


@pytest.mark.parametrize(
    "body",
    [
        "1. Solution: positive\n2. Solution: p-substrate",
        "Rubrics Points\n1. Timely submission of the question paper\n2. No handwritten data or diagrams\nSignature of HOD",
        "Solutions with Scheme\nQuiz\n1. 0, 0.553\nTest\n2. Applying the transform gives zero.",
        "1. Answer FIVE full questions from Part B. In Part B question number 2 is compulsory.",
    ],
)
def test_not_prompts(body):
    """Do not reintroduce rejected answer material via paragraph fallback."""
    assert not parse_question_records("[[PAGE 1]]\n" + body)


def test_quiz_test_and_footer():
    """An explicit section overrides defaults without relabeling the next test."""
    text = "Quiz - I\n1. Define memory.\nTest\n1. Explain address decoding.\nBT-Blooms Taxonomy\nMarks Distribution"
    rows = parse_question_records(text)
    assert [(q.prompt, q.question_kind) for q in rows] == [
        ("Define memory.", "quiz"),
        ("Explain address decoding.", "main"),
    ]


def test_ocr_rows():
    """Separate pipe-delimited OCR cells and keep the right marks with the right question."""
    text = "[[PAGE 1]]\nPart A\n1 | Define a compiler. | 2 | L1 | CO1 |\n2 | State one use of a linker. | 3 | L2 | CO2 |"
    rows = parse_question_records(text, plain_pages={1})
    assert [(q.prompt, q.marks) for q in rows] == [
        ("Define a compiler.", 2),
        ("State one use of a linker.", 3),
    ]


def test_mixed_page_and_formula():
    """Stop before worked solutions and retain a visual reference for ambiguous notation."""
    rows = parse_question_records(
        "[[PAGE 1]]\n1. Find the eigenvalues of matrix A = [2 14 5].\n2. Use Fig. 1 to find I.\nSCHEME AND SOLUTIONS\n1. The result is 20."
    )
    assert len(rows) == 2
    assert all(q.source_extraction_partial for q in rows)


def test_printed_table():
    """Read cells in print order, with nested case items kept inside the parent question."""
    fitz = pytest.importorskip("fitz")
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((50, 50), "Course Code: CS111   CIE - I")
        page.insert_text((50, 75), "PART B")
        xs = [40, 85, 420, 460, 490, 520]
        for x in xs:
            page.draw_line((x, 90), (x, 270))
        for y in (90, 120, 210, 240, 270):
            page.draw_line((40, y), (520, y))
        for y, cells in [
            (110, ["Q.No.", "Question", "M", "BT", "CO"]),
            (
                140,
                [
                    "1",
                    "Read the scenario about server downtime.\n1. Identify the error.\n2. Suggest a fix.",
                    "10",
                    "2",
                    "1",
                ],
            ),
            (230, ["2a", "Describe backup methods.", "04", "L2", "01"]),
            (260, ["2b", "Explain how to verify a restore.", "6", "2", "1"]),
        ]:
            for x, cell in zip(xs, cells):
                page.insert_text((x + 3, y), cell, fontsize=9)
        raw = doc.tobytes()
    pages = list(PdfReader(BytesIO(raw)).pages)
    result = select_question_paper_extraction(
        pages,
        mark_exam_page(1, pages[0].extract_text()),
        pdf_data=raw,
        max_chars=10000,
        part_a_is_quiz=True,
    )
    assert [(q.question_number, q.subpart, q.marks) for q in result.questions] == [
        ("1", None, 10),
        ("2", "a", 4),
        ("2", "b", 6),
    ]
    assert "Suggest a fix" in result.questions[0].prompt
    assert all(q.source_box and q.paper_part == "B" for q in result.questions)


def test_scheme_continuation_until_next_quiz():
    """A repeated USN field alone cannot turn worked answers into questions."""
    from ml.preprocessing.exam_cells import reconcile_cells
    from ml.preprocessing.question_parser import ParsedQuestion

    fitz = pytest.importorskip("fitz")
    with fitz.open() as doc:
        for text in (
            "CIE - II Scheme and Solutions\n1. Apply this identity to obtain the result.",
            "USN\n2. Substitute the values calculated on the previous page.",
            "Part-B-Quiz-I: Questions M BT CO\n1. Community Cloud",
            "USN Date: 26/11/24 Quiz-1 Maximum Marks: 10\n1. Define a signal.",
        ):
            doc.new_page().insert_text((50, 50), text)
        rows = [
            ParsedQuestion("Example text", None, "main", source_page=i)
            for i in (1, 2, 3, 4)
        ]
        result = reconcile_cells(
            doc.tobytes(), rows, part_a_is_quiz=True, max_chars=10000
        )
    assert [(q.source_page, q.question_kind) for q in result] == [(4, "quiz")]


def test_grade_anchors_need_both_parts_and_consistent_columns():
    """Keep unreadable labels empty and reject data that lacks a second grading column."""
    from ml.preprocessing.exam_positioned_table import Word, rows_from_grades

    words = [
        Word(t, x, 40, 10)
        for t, x in [
            ("No", 40),
            ("Questions", 220),
            ("M", 450),
            ("BT", 480),
            ("CO", 510),
        ]
    ]
    words.extend([Word("Part-A", 220, 60, 10), Word("Part-B", 220, 160, 10)])
    for y, mark in [
        (80, "2"),
        (110, "2"),
        (140, "2"),
        (180, "10"),
        (210, "10"),
        (240, "10"),
    ]:
        words.extend(
            [
                Word("Explain the process.", 200, y, 10),
                Word(mark, 450, y, 10),
                Word("L2", 480, y, 10),
                Word("CO1", 510, y, 10),
            ]
        )
    rows = rows_from_grades(words, 560, source_page=1, part_a_is_quiz=True)
    assert [(row.question_kind, row.marks) for row in rows] == [("quiz", 2)] * 3 + [
        ("main", 10)
    ] * 3
    assert all(
        row.question_number is None and row.source_extraction_partial for row in rows
    )
    for stripped in ({"Part-B"}, {"CO1", "L2"}):
        assert not rows_from_grades(
            [w for w in words if w.text not in stripped],
            560,
            source_page=1,
            part_a_is_quiz=True,
        )


def test_empty_table_retry_cannot_restore_a_marking_scheme(monkeypatch):
    """Check the last OCR fallback independently of the plain text parser."""
    from ml.preprocessing import exam_table_ocr

    fitz = pytest.importorskip("fitz")
    with fitz.open() as doc:
        doc.new_page().insert_text(
            (40, 40),
            "CIE - III(Improvement ): Scheme\nPART-A\n1. Define a transaction.",
        )
        monkeypatch.setattr(
            exam_table_ocr,
            "_recover_curved_table",
            lambda *a, **kw: pytest.fail("retried scheme"),
        )
        assert not exam_table_ocr.recover_exam_table(
            doc.tobytes(), part_a_is_quiz=True, max_chars=1000
        )


def test_inline_keys_require_independent_evidence():
    """A single blank answer field does not establish a marking scheme."""
    from ml.preprocessing.exam_cells import is_answer_sheet

    assert is_answer_sheet(
        "1. Define A. ANS: first definition. 2. Define B. ANS: second definition."
    )
    assert not is_answer_sheet(
        "Part A Quiz 1. Name a register. Answer: ____ 2. Define a word. Answer: ____"
    )
