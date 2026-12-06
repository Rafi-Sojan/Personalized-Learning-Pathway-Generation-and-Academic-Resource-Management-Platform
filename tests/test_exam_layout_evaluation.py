"""Verify identity and marks metrics separate missing rows, ambiguity, and field errors."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services.syllabus_service import SyllabusTopic
from ml.concept_mapping.concept_identity import source_concept_identity
from ml.preprocessing.exam_pdf import select_question_paper_extraction
from ml.preprocessing.question_parser import ParsedQuestion, parse_question_records
from scripts.evaluate_exam_layout import load_annotation, score_identities, score_marks, score_topic_mapping


def test_exam_layout_metrics_count_exact_identities_once() -> None:
    """Match Part, subpart and assessment together and expose unexpected source pages."""
    expected = [(1, "A", "1.1", "", "test"), (1, "B", "2", "a", "test")]
    text = """[[PAGE 1]]
CIE 1 Question Paper
Part A
1.1 First question.
1.1 Duplicate question.
Part B
2b Wrong subpart.
[[PAGE 2]]
3a Additional question.
"""
    assert score_identities(expected, parse_question_records(text, part_a_is_quiz=True)) == {
        "expected": 2,
        "predicted": 4,
        "matched": 1,
        "precision": 0.25,
        "recall": 0.5,
        "pages": [
            {"source_page": 1, "expected": 2, "predicted": 3, "matched": 1},
            {"source_page": 2, "expected": 0, "predicted": 1, "matched": 0},
        ],
    }


def test_mark_metric_distinguishes_identity_and_value_failures() -> None:
    """Require an unambiguous matching identity before comparing the printed marks."""
    expected = {(1, "B", str(n), "", "test"): value for n, value in enumerate([0, None, 6, 7, 8, 9, None], 1)}
    predictions = [
        ParsedQuestion("Example question", "B", "main", str(number), marks=marks, source_page=1, assessment_type="test")
        for number, marks in [(1, 0), (2, None), (3, 5), (4, None), (6, 9), (6, 9), (7, 2)]
    ]
    review_items: list[dict[str, object]] = []
    assert score_marks(expected, predictions, review_items=review_items) == {
        "annotated_rows": 7,
        "expected_marks": 5,
        "exact_marks": 1,
        "correct_blanks": 1,
        "wrong_marks": 2,
        "missing_marks": 1,
        "missing_rows": 1,
        "duplicate_rows": 1,
    }
    assert [(row["question_number"], row["reason"], row["reviewer_decision"]) for row in review_items] == [
        ("3", "wrong_marks", None), ("4", "missing_marks", None), ("5", "missing_rows", None),
        ("6", "duplicate_rows", None), ("7", "wrong_marks", None),
    ]


def test_mark_annotations_keep_unreviewed_fields_distinct_from_printed_blanks(tmp_path: Path) -> None:
    """Accept partial annotations while rejecting ambiguous or invalid source mark values."""
    paper = tmp_path / "paper.pdf"
    paper.write_bytes(b"synthetic annotation binding")
    path = tmp_path / "annotations.json"
    identity = {"source_page": 1, "paper_part": "B", "assessment_type": "test"}
    rows = [{**identity, "question_number": "1"}, {**identity, "question_number": "2", "marks": None}]
    data = {"paper_sha256": hashlib.sha256(paper.read_bytes()).hexdigest(), "questions": rows}
    path.write_text(json.dumps(data), encoding="utf-8")
    identities, marks = load_annotation(path, paper)
    assert len(identities) == 2
    assert marks == {(1, "B", "2", "", "test"): None}

    rows.append({**identity, "question_number": "2"})
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="requires a unique"):
        load_annotation(path, paper)

    rows[-1] = {**identity, "question_number": "3", "marks": True}
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid marks"):
        load_annotation(path, paper)


def test_topic_metric_reports_upstream_loss_without_counting_it_as_abstention() -> None:
    """Keep missing rows, duplicate rows, and absent or ambiguous candidates out of precision."""
    topic = source_concept_identity("Binary Search Trees", "I", None)
    ambiguous = source_concept_identity("Applications", "I", None)
    missing = source_concept_identity("Hash functions", "II", None)
    expected = {
        (1, "B", str(number), "", "test"): concept
        for number, concept in enumerate((topic, topic, missing, None, ambiguous, topic), 1)
    }
    candidates = [
        SyllabusTopic("Binary Search Trees", "I", 4),
        SyllabusTopic("Applications", "I", 4, parent_label="Algorithms"),
        SyllabusTopic("Applications", "I", 4, parent_label="Software"),
    ]
    rows = [
        ParsedQuestion(prompt, "B", "main", number, source_page=1, assessment_type="test")
        for number, prompt in [
            ("1", "Explain binary search trees."),
            ("3", "Explain hash functions."),
            ("4", "Count the letters in alphabet order."),
            ("5", "Describe the applications."),
            ("6", "Define binary search trees."),
            ("6", "A duplicate of the previous extraction."),
        ]
    ]
    report = score_topic_mapping(expected, candidates, rows)
    assert report["counts"] == {
        "correct_mapping": 1, "incorrect_mapping": 0, "correct_abstention": 1,
        "missed_mapping": 0, "missing_question": 1, "duplicate_question": 1,
        "missing_concept": 1, "ambiguous_concept": 1,
    }
    assert report["evaluated_match_precision"] == 1.0
    assert report["end_to_end_match_recall"] == 0.2
    assert report["shortlist_at_5"] == {"eligible_rows": 1, "hits": 1, "eligible_recall": 1.0, "end_to_end_recall": 0.2}

    comparison = score_topic_mapping(expected, candidates, rows, reranker=lambda prompt, topics: [0.0, 1.0, 0.0])
    assert comparison["reranker_experiment"] == {
        "eligible_rows": 1, "lexical_shortlists_with_candidates": 1, "lexical_top_one_correct": 1,
        "reranked_shortlist_top_one_correct": 1, "reranked_corpus_top_one_correct": 0,
        "reranked_corpus_top_five_hits": 1,
    }


def test_layout_fallback_preserves_classified_rows_on_intact_pages() -> None:
    """Decline a higher-count layout if it replaces a reliable label on a different page."""
    plain = """[[PAGE 1]]
Course code: MA211TC
CIE-1
1.1
1.2
1.3
1.4
PART A
PART B
[[PAGE 2]]
PART B
2a Explain elimination.
"""
    first_layout = """Course code: MA211TC
CIE-1
PART A
1.1 Find the derivative.
1.2 Calculate the rank.
1.3 Identify the vector.
1.4 Describe the solution.
PART B
"""
    pages = [
        SimpleNamespace(extract_text=lambda **_: first_layout),
        SimpleNamespace(extract_text=lambda **_: "PART B\n2b Explain elimination."),
    ]
    selected = select_question_paper_extraction(pages, plain, max_chars=5000, part_a_is_quiz=True)
    assert selected.mode == "layout_reconciled"
    assert [row.subpart for row in selected.questions if row.source_page == 2] == ["a"]


def test_layout_repairs_column_fragments_without_swallowing_printed_options() -> None:
    """Replace a duplicate from the text stream and preserve rows in an ambiguous OR section."""
    raw_page = "PART B\n1a Explain binary search.\n1a x = y + z\n2b Describe merge sort."
    visual_page = "PART B\n1a Explain binary search.\n2b Describe merge sort."
    first = SimpleNamespace(extract_text=lambda **_: visual_page)
    second = SimpleNamespace(extract_text=lambda **_: visual_page.replace("2b", "OR\n2b"))
    selected = select_question_paper_extraction(
        [first, second], f"[[PAGE 1]]\n{raw_page}\n[[PAGE 2]]\n{raw_page}",
        max_chars=5000, part_a_is_quiz=True,
    )
    assert selected.mode == "layout_reconciled"
    assert [(q.source_page, q.question_number, q.subpart) for q in selected.questions] == [
        (1, "1", "a"), (1, "2", "b"), (2, "1", "a"), (2, "1", "a"), (2, "2", "b"),
    ]


def test_layout_can_reconcile_a_page_with_distinct_printed_alternative_numbers() -> None:
    """Require the visible left-column numbers on both sides of OR to survive."""
    plain = """[[PAGE 1]]
PART B
3 a Prove the recurrence relation.
3 a x = y
4 a Describe the expansion.
"""
    layout = "PART B\n3   a   Prove the recurrence relation.\n        OR\n4   a   Describe the expansion."
    pages = [SimpleNamespace(extract_text=lambda **_: layout)]
    chosen = select_question_paper_extraction(pages, plain, max_chars=2000, part_a_is_quiz=True)
    assert chosen.mode == "layout_reconciled"
    assert [(row.question_number, row.subpart) for row in chosen.questions] == [("3", "a"), ("4", "a")]
