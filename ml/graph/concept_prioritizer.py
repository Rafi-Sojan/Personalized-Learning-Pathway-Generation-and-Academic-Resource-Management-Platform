"""Dependency-safe, evidence-aware prioritization for learner roadmaps."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import math

from .dependency_graph import topological_order


ROADMAP_ALGORITHM_VERSION = "rvce-evidence-priority-v2"


@dataclass(frozen=True)
class QuestionEvidence:
    """Represent one dated, reviewed historical question used by roadmap ranking."""

    year: int
    marks: float | None = None


@dataclass(frozen=True)
class ConceptPriorityInput:
    """Contain bounded, explainable features for one incomplete concept."""

    concept_id: str
    name: str
    difficulty: int = 1
    mastery_score: float | None = None
    source_page: int | None = None
    unit_label: str | None = None
    unit_sequence: int | None = None
    evidence: tuple[QuestionEvidence, ...] = ()


@dataclass(frozen=True)
class PriorityDecision:
    """Return a concept's constrained order, score components, and rationale."""

    concept_id: str
    score: float
    evidence_score: float
    mastery_gap: float
    difficulty_score: float
    unlock_count: int
    reasons: tuple[str, ...]


def _clamp(value: float, lower: float, upper: float) -> float:
    """Bound a numeric feature before it contributes to a priority score."""
    return max(lower, min(upper, value))


def _evidence_score(evidence: Sequence[QuestionEvidence], current_year: int) -> float:
    """Normalize reviewed recurrence, recency, and marks without unbounded growth."""
    weighted = sum(
        (1 / (1 + max(current_year - item.year, 0) * 0.15))
        * (1 + _clamp(item.marks or 0.0, 0.0, 100.0) / 100)
        for item in evidence
    )
    return 1 - math.exp(-weighted / 3.0)


def _dependency_layers(
    concepts: Mapping[str, ConceptPriorityInput], parents: dict[str, list[str]],
) -> tuple[dict[str, int], dict[str, tuple[int, int]]]:
    """Count distinct descendants and assign each concept its earliest required unit and layer."""
    try:
        order = topological_order(parents)
    except ValueError as exc:
        # Keep the API error bounded even when a cycle blocks an entire course.
        raise ValueError("dependency graph contains a cycle") from exc

    last = max((item.unit_sequence or 0 for item in concepts.values()), default=0) + 1
    units = {node: item.unit_sequence if item.unit_sequence is not None else last for node, item in concepts.items()}
    descendants = dict.fromkeys(order, 0)
    # One bit per concept counts shared descendants once, even across diamond paths.
    for index in reversed(range(len(order))):
        child = order[index]
        for parent in parents[child]:
            descendants[parent] |= descendants[child] | (1 << index)
            if units[parent] > units[child]:
                if concepts[parent].unit_sequence is not None:
                    raise ValueError("dependency graph conflicts with syllabus unit order")
                # An unnumbered prerequisite belongs with its earliest dependent.
                units[parent] = units[child]

    layers: dict[str, tuple[int, int]] = {}
    for node in order:
        depth = max(
            (layers[parent][1] + 1 for parent in parents[node] if units[parent] == units[node]),
            default=0,
        )
        layers[node] = units[node], depth
    return {node: bits.bit_count() for node, bits in descendants.items()}, layers


def prioritize_with_dependencies(
    concepts: Iterable[ConceptPriorityInput],
    prerequisites: Mapping[str, Sequence[str]],
    *,
    current_year: int,
) -> list[PriorityDecision]:
    """Order concepts by unit and prerequisites, then rank each eligible layer by learning value.

    Source unit order and accepted prerequisites are hard constraints. Within
    the currently eligible unit, the score combines reviewed historical
    evidence (38%), learner mastery gap (30%), downstream unlock value (17%),
    and difficulty (15%).
    """
    by_id = {concept.concept_id: concept for concept in concepts}
    filtered_prerequisites = {
        concept_id: [parent for parent in prerequisites.get(concept_id, ()) if parent in by_id]
        for concept_id in by_id
    }
    unlock_counts, layers = _dependency_layers(by_id, filtered_prerequisites)
    max_unlock = max(unlock_counts.values(), default=0)
    features: dict[str, PriorityDecision] = {}
    for concept_id, concept in by_id.items():
        evidence_score = _evidence_score(concept.evidence, current_year)
        mastery = _clamp(concept.mastery_score if concept.mastery_score is not None else 0.0, 0.0, 100.0)
        mastery_gap = (100 - mastery) / 100
        difficulty_score = _clamp(float(concept.difficulty), 1.0, 5.0) / 5
        unlock_score = unlock_counts[concept_id] / max_unlock if max_unlock else 0.0
        score = 0.38 * evidence_score + 0.30 * mastery_gap + 0.17 * unlock_score + 0.15 * difficulty_score
        evidence_reason = (
            f"{len(concept.evidence)} verified historical questions"
            if concept.evidence
            else "no dated verified historical evidence"
        )
        features[concept_id] = PriorityDecision(
            concept_id=concept_id,
            score=round(score, 4),
            evidence_score=round(evidence_score, 4),
            mastery_gap=round(mastery_gap * 100, 2),
            difficulty_score=round(difficulty_score, 4),
            unlock_count=unlock_counts[concept_id],
            reasons=(
                evidence_reason,
                f"mastery gap {mastery_gap * 100:.0f}%",
                f"concept difficulty {int(_clamp(float(concept.difficulty), 1.0, 5.0))}/5",
                f"unlocks {unlock_counts[concept_id]} downstream concepts",
                f"priority score {score:.3f} ({ROADMAP_ALGORITHM_VERSION})",
            ),
        )

    ordered = sorted(by_id, key=lambda node: (
        layers[node],
        -features[node].score,
        by_id[node].source_page or 0,
        (by_id[node].unit_label or "").casefold(),
        by_id[node].name.casefold(),
        node,
    ))
    return [features[node] for node in ordered]


def prioritize(concepts: list[dict]) -> list[dict]:
    """Preserve the legacy dictionary API using the v2 feature scorer."""
    active = [item for item in concepts if item.get("status") != "completed"]
    completed = [item for item in concepts if item.get("status") == "completed"]
    inputs = [
        ConceptPriorityInput(
            concept_id=str(item.get("id", index)),
            name=str(item.get("name", item.get("id", index))),
            difficulty=int(item.get("difficulty", 1)),
            mastery_score=float(item["score"]) if item.get("score") is not None else None,
        )
        for index, item in enumerate(active)
    ]
    decisions = prioritize_with_dependencies(inputs, {}, current_year=0)
    by_identifier = {str(item.get("id", index)): item for index, item in enumerate(active)}
    return [by_identifier[decision.concept_id] for decision in decisions] + completed
