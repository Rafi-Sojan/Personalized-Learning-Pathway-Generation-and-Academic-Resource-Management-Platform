"""Exercise geometric table recovery with explicit source landmarks."""

from ml.preprocessing.exam_positioned_table import Word, rows_from_words
from ml.preprocessing.question_parser import parse_question_records


def test_repeated_table_headers_preserve_dotted_quiz_labels_and_main_subparts() -> None:
    """Recover independent section counters while preserving the physical source page."""
    words = [Word("CIE-I", 450, 40, 20)]
    for y, part in [(90, "PART-A"), (280, "PART-B")]:
        words.extend(Word(label, x, y, 20) for label, x in [("Q.No", 70), (part, 440), ("M", 815), ("BT", 870), ("CO", 925)])
    for y, label, prompt, marks in [
        (140, "1.1", "Define uniform acceleration.", "2"),
        (200, "1.2", "State the general law of motion.", "2"),
        (340, "1(a)", "Discuss variable acceleration in a plane.", "6"),
        (410, "1(b)", "Explain how friction affects the result.", "4"),
    ]:
        words.extend(Word(text, x, y, 20) for text, x in [(label, 70), (prompt, 440), (marks, 815)])
    rows = rows_from_words(words, 1000, source_page=3, part_a_is_quiz=True)
    assert [(row.paper_part, row.question_number, row.subpart, row.marks, row.question_kind) for row in rows] == [
        ("A", "1.1", None, 2, "quiz"), ("A", "1.2", None, 2, "quiz"),
        ("B", "1", "a", 6, "main"), ("B", "1", "b", 4, "main"),
    ]
    assert all(row.assessment_type == "test" and row.source_page == 3 and row.source_extraction_partial for row in rows)
    assert rows_from_words([*words, Word("Scheme and Solutions", 480, 55, 20)], 1000,
                           source_page=3, part_a_is_quiz=True) == []


def test_recognizes_detached_quiz_numbers_and_period_before_subparts() -> None:
    """Avoid repeated base identifiers when source text separates the labels from the prompt."""
    paper = """[[PAGE 1]]
CIE 1 Question Paper
1. Allowed Materials: Only prescribed textbooks are permitted.
2. No Sharing: Students must work independently.
PART A
1.1
Define uniform acceleration. (2 marks)
1.2
State the law of motion. (2 marks)
PART B
2. (a) Discuss motion in a plane. (6 marks)
2. (b) Explain the frictional forces. (4 marks)
"""
    rows = parse_question_records(paper, part_a_is_quiz=True)
    assert [(row.question_number, row.subpart) for row in rows] == [("1.1", None), ("1.2", None), ("2", "a"), ("2", "b")]
    assert [row.marks for row in rows] == [2, 2, 6, 4]


def test_positioned_cie_without_part_or_number_column_headings() -> None:
    """Require a visible number rail and preserve the absence of a Part heading."""
    words = [Word(text, x, y, 20) for text, x, y in [
        ("CIE-I", 440, 30), ("Questions", 440, 100), ("Marks", 815, 100), ("BT", 870, 100), ("CO", 925, 100),
        ("1", 70, 160), ("Define uniform acceleration.", 440, 160), ("2", 815, 160),
        ("2", 72, 225), ("Describe the forces on the object.", 440, 225), ("4", 815, 225),
        ("3", 71, 295), ("Compute the speed after five seconds.", 440, 295), ("4", 815, 295),
    ]]
    rows = rows_from_words(words, 1000, source_page=2, part_a_is_quiz=True)
    assert [(row.question_number, row.paper_part, row.marks) for row in rows] == [
        ("1", None, 2), ("2", None, 4), ("3", None, 4),
    ]
    assert all(row.source_page == 2 and row.source_extraction_partial and row.question_kind == "main" for row in rows)
