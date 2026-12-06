"""Regression coverage for row-number reconstruction on photographed papers."""

import pytest

from ml.preprocessing.exam_table_ocr import _fill_ordered_labels


def _exam_rows(labels: list[int | None]) -> list[tuple[str, int | None, str, float]]:
    """Build two sections with independent printed row numbering."""
    return [("A", label, "A quiz question", 2) for label in labels] + [("B", 1, "A main question", 10)]


def test_reconstructs_edge_labels_with_three_consistent_printed_anchors() -> None:
    """Recover both edges of a photographed sequence and flag the inferred labels."""
    result = _fill_ordered_labels(_exam_rows([None, 2, 3, 4, None]))
    assert result is not None
    assert [(part, number, inferred) for part, number, inferred, _, _ in result] == [
        ("A", 1, True), ("A", 2, False), ("A", 3, False), ("A", 4, False), ("A", 5, True), ("B", 1, False),
    ]


@pytest.mark.parametrize("labels", [[None, 2, 2, 4, None], [None, 2, 4, 5, None], [1, None, 3, None, 5], [1, None, 3]])
def test_rejects_ambiguous_printed_numbering(labels: list[int | None]) -> None:
    """Reject duplicates, contradictory anchors, and insufficient printed support."""
    assert _fill_ordered_labels(_exam_rows(labels)) is None
