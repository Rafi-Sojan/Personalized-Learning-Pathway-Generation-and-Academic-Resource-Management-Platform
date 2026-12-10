import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from app.integrations import scoring_client
from app.integrations.scoring_client import rank_concepts, score_concept


def test_scoring_prioritizes_learning_gap() -> None:
    """Verify a larger learning gap raises the priority score."""
    assert score_concept(2, 0) > score_concept(2, 80)


def test_python_scoring_fallback_matches_native_readiness_contract(monkeypatch) -> None:
    """Verify unavailable prerequisites reduce and reorder fallback priority like C++."""
    monkeypatch.setattr(scoring_client, "settings", replace(scoring_client.settings, scoring_engine_path=""))
    ready_score = score_concept(2, 0, prerequisite_ready=True)
    blocked_score = score_concept(2, 0, prerequisite_ready=False)
    assert blocked_score == ready_score * 0.25
    ranked = rank_concepts([
        {"id": "blocked", "difficulty": 5, "progress": 0, "prerequisite_ready": False},
        {"id": "ready", "difficulty": 2, "progress": 0, "prerequisite_ready": True},
    ])
    assert [item["id"] for item in ranked] == ["ready", "blocked"]


@pytest.fixture
def native_cli() -> Path:
    """Locate the explicitly configured scoring binary for process-level checks."""
    if not scoring_client.settings.scoring_engine_path:
        pytest.skip("Set SCORING_ENGINE_PATH to run with a built scoring-cli")
    binary = Path(scoring_client.settings.scoring_engine_path).resolve()
    assert binary.is_file(), f"Missing configured scoring-cli: {binary}"
    return binary


def test_native_matches_fallback_scores_and_stable_order(native_cli: Path, monkeypatch) -> None:
    """Compare both execution paths on fractional scores, half-cent ties, and stable ranking."""
    concepts = [
        {"id": f"tie-{i}", "difficulty": 2, "progress": 1.666 if i % 2 else 1.667}
        for i in range(32)
    ] + [
        {"id": "half-even-down", "progress": 98.125},
        {"id": "half-even-up", "progress": 99.375},
        {"id": "fractional", "progress": 12.34567, "prerequisite_ready": False},
        {"id": "separate-products", "difficulty": 2, "progress": 0.225},
    ]
    expected = (
        [{"id": "separate-products", "score": 99.87}]
        + [{"id": f"tie-{i}", "score": 99.0} for i in range(32)]
        + [
            {"id": "half-even-down", "score": 21.12},
            {"id": "half-even-up", "score": 20.38},
            {"id": "fractional", "score": 18.15},
        ]
    )
    configured = scoring_client.settings
    monkeypatch.setattr(scoring_client, "settings", replace(configured, scoring_engine_path=""))
    assert rank_concepts(concepts) == expected

    monkeypatch.setattr(scoring_client, "settings", replace(configured, scoring_engine_path=str(native_cli)))
    monkeypatch.setattr(scoring_client, "score_concept", lambda *args: pytest.fail("Native call fell back"))
    assert rank_concepts(concepts) == expected


def test_cli_accepts_finite_numeric_fields(native_cli: Path) -> None:
    """Preserve finite progress, integer flags, and score precision across the CLI."""
    result = subprocess.run(
        [str(native_cli), "--stdin"],
        input=b"\r\nwide|10000| +3.3121e1 | -1\r\ntiny|1|5e-324|0",
        capture_output=True,
        check=True,
    )
    assert result.stdout.decode().splitlines() == ["wide|200040.13", "tiny|20.00"]


@pytest.mark.parametrize("bad_row", [
    "missing|1|0", "|1|0|1", "extra|1|0|1|other",
    "bad|two|0|1", "suffix|2x|0|1", "suffix|1|5x|1", "suffix|1|5|1x",
    "overflow|99999999999999999999|0|1", "overflow|1|1e999|1",
    "nonfinite|1|nan|1", "nonfinite|1|inf|1",
])
def test_cli_rejects_malformed_batch(native_cli: Path, bad_row: str) -> None:
    """Reject the whole batch and identify the malformed input line."""
    result = subprocess.run(
        [str(native_cli), "--stdin"], input=f"valid|2|0|1\n{bad_row}\n", text=True, capture_output=True,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert "line 2" in result.stderr
