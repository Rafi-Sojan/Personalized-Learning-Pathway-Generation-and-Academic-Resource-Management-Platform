import math

import pytest

from ml.evaluation.chronological_ranking import evaluate_chronological_frequency
from ml.evaluation.ranking_metrics import hit_rate, ndcg


def test_chronological_frequency_never_uses_held_out_year() -> None:
    """Use only earlier paper years when ranking concepts for each held-out year."""
    result = evaluate_chronological_frequency([
        {"year": 2022, "concept_id": "graphs"},
        {"year": 2022, "concept_id": "graphs"},
        {"year": 2023, "concept_id": "trees"},
        {"year": 2024, "concept_id": "graphs"},
        {"year": 2024, "concept_id": "trees"},
        {"year": 2024, "concept_id": None},
        {"year": 2024, "concept_id": "unreviewed", "review_status": "pending_review"},
    ], k=2)
    assert result["evaluation_years"] == 2
    assert result["by_year"] == [
        {"year": 2023, "history_years": 1, "hit_rate_at_k": 0.0, "ndcg_at_k": 0.0},
        {"year": 2024, "history_years": 2, "hit_rate_at_k": 1.0, "ndcg_at_k": 1.0},
    ]


def test_duplicate_recommendations_consume_slots_without_extra_gain() -> None:
    """Only the first hit for each relevant concept earns discounted gain."""
    items = ["graphs", "graphs", "trees"]
    expected = (1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert ndcg(items, {"graphs", "trees"}, 3) == pytest.approx(expected)
    assert ndcg(items, {"graphs"}, 3) == 1
    assert hit_rate(items, {"graphs"}, -1) == 0


def test_fractional_exam_year_cannot_enter_training_history() -> None:
    """A malformed year cannot silently create training evidence for a held-out year."""
    result = evaluate_chronological_frequency([
        {"year": 2022.5, "concept_id": "spurious"},
        {"year": "2023", "concept_id": "graphs"},
        {"year": 2024.0, "concept_id": "graphs"},
    ])
    assert result["evaluation_years"] == 1
    assert result["mean_ndcg_at_k"] == 1
