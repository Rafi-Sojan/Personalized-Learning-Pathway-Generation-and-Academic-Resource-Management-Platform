"""Exercise course workload, calendar feasibility and prerequisite ordering together."""

from dataclasses import replace
from datetime import date

import pytest

from ml.graph.concept_prioritizer import ConceptPriorityInput, prioritize_with_dependencies
from ml.scheduling.course_roadmap import ActivityDemand, build_concept_demands, schedule_activity_demands
from ml.scheduling.schedule_optimizer import fit_to_daily_budget


MONDAY = date(2026, 11, 9)
WEDNESDAY = date(2026, 11, 11)


def _activities(kind: str, minutes: int, mode: str = "full_term") -> list[ActivityDemand]:
    """Expand a synthetic reviewed concept with distinct teaching and retrieval evidence."""
    return build_concept_demands(
        demand_prefix=kind, course_id=kind, course_code=kind, course_title=kind,
        concept_id="topic", concept_name="Topic", course_type=kind, base_minutes=minutes,
        mode=mode, mastery_score=None, reason="Reviewed", assessment_scope="both",
        syllabus_version_id="v1", unit_label="I", source_page=3,
        main_question_ids=("main",), quiz_question_ids=("quiz",),
    )


@pytest.mark.parametrize(("kind", "expected"), [
    ("theory", [90, 50, 40, 20]),
    ("numerical_theory", [50, 40, 80, 30]),
    ("theory_lab", [70, 30, 70, 30]),
    ("programming", [40, 50, 70, 30, 10]),
    ("project", [20, 90, 50, 20, 20]),
    ("cad", [30, 50, 90, 30]),
    ("language", [20, 36, 36, 36, 52, 20]),
    ("objective_hss", [70, 50, 50, 30]),
    ("health_practice", [30, 110, 40, 20]),
])
def test_feasible_template_shares_survive_minimum_block(kind: str, expected: list[int]) -> None:
    """Preserve the full template percentages when every share already meets the floor."""
    assert [item.minutes for item in _activities(kind, 200)] == expected


def test_floor_redistributes_only_constrained_shares() -> None:
    """Give review ten minutes and distribute the other 50 in the original 45:25:20 ratio."""
    demands = _activities("theory", 60)
    assert [item.minutes for item in demands] == [25, 14, 11, 10]
    assert demands[2].evidence_question_ids == ("quiz",)


@pytest.mark.parametrize(("kind", "first"), [
    ("project", "plan"), ("programming", "learn"), ("cad", "learn"),
    ("language", "diagnostic"), ("health_practice", "learn"),
])
def test_compressed_mix_retains_opening_step(kind: str, first: str) -> None:
    """Keep the introductory activity before practice when a CIE budget fits two blocks."""
    demands = _activities(kind, 40, "cie")
    assert demands[0].activity_type == first
    assert len(demands) == 2
    assert min(item.minutes for item in demands) >= 10
    assert sum(item.minutes for item in demands) == 22


def test_semester_balances_minutes_across_unequal_activity_sizes() -> None:
    """A single long demand should share both usable days with six language activities."""
    queues = {"language": _activities("language", 60), "generic": _activities("generic", 60)}
    sessions = schedule_activity_demands(
        queues, start_date=MONDAY, target_date=WEDNESDAY, daily_minutes=60, unavailable_weekdays=[1],
    )
    for kind, demands in queues.items():
        course = [item for item in sessions if item.course_id == kind]
        for day in (MONDAY, WEDNESDAY):
            assert sum(item.minutes for item in course if item.scheduled_date == day) == 30
        assert list(dict.fromkeys(item.demand_id for item in course)) == [d.demand_id for d in demands]
        assert all(item.source_page == 3 and item.syllabus_version_id == "v1" for item in course)


def test_indivisible_daily_budget_does_not_charge_all_rounding_to_last_course() -> None:
    """Spread 61 minutes over three equally backlogged courses within one minute."""
    topic = _activities("generic", 90)[0]
    queues = {key: [replace(topic, demand_id=key, course_id=key)] for key in "abc"}
    sessions = schedule_activity_demands(
        queues, start_date=MONDAY, target_date=MONDAY, daily_minutes=61, allow_partial=True,
    )
    totals = [sum(s.minutes for s in sessions if s.course_id == key) for key in queues]
    assert sorted(totals) == [20, 20, 21]


def test_reject_teaching_after_reserved_revision_in_same_queue() -> None:
    """Refuse contradictory input before emitting any end-of-plan revision prematurely."""
    topic = _activities("generic", 30)[0]
    revision = replace(topic, demand_id="rev", activity_type="final_revision")
    with pytest.raises(ValueError, match="revision"):
        schedule_activity_demands(
            {"generic": [revision, topic]}, start_date=MONDAY, target_date=MONDAY, daily_minutes=60,
        )


def test_deadline_includes_revision_and_only_usable_days() -> None:
    """Report a one-minute deficit and the rounded daily minimum, keeping previews bounded."""
    teaching = _activities("generic", 105)[0]
    revision = replace(teaching, demand_id="rev", activity_type="final_revision", minutes=16)
    queues = {"generic": [teaching, revision]}
    with pytest.raises(ValueError, match=r"121 required.*120 available.*61 minutes per study day"):
        schedule_activity_demands(
            queues, start_date=MONDAY, target_date=WEDNESDAY, daily_minutes=60, unavailable_weekdays=[1],
        )
    preview = schedule_activity_demands(
        queues, start_date=MONDAY, target_date=WEDNESDAY, daily_minutes=60,
        unavailable_weekdays=[1], allow_partial=True,
    )
    assert [(s.activity_type, s.minutes) for s in preview] == [
        ("learn", 60), ("learn", 45), ("final_revision", 15),
    ]


def test_reject_nonprogressing_session_limit_before_processing_queues() -> None:
    """Use empty input to safely detect a session limit that would stall a nonempty plan."""
    with pytest.raises(ValueError, match="session"):
        schedule_activity_demands({}, start_date=MONDAY, target_date=MONDAY, daily_minutes=60, max_session_minutes=0)


def test_negative_demand_cannot_create_extra_daily_capacity() -> None:
    """Reject invalid demand instead of emitting negative sessions and overbooking teaching."""
    topic = _activities("generic", 70)[0]
    with pytest.raises(ValueError, match="positive"):
        schedule_activity_demands(
            {"generic": [replace(topic, demand_id="bad", minutes=-10), topic]},
            start_date=MONDAY, target_date=MONDAY, daily_minutes=60,
        )


def test_only_required_unsequenced_ancestors_can_interrupt_printed_units() -> None:
    """Keep unrelated work and later-unit prerequisites out of a short first-unit preview."""
    concepts = [
        ConceptPriorityInput("first", "First", unit_sequence=1),
        ConceptPriorityInput("second", "Second", unit_sequence=2),
        ConceptPriorityInput("bridge", "Bridge"),
        ConceptPriorityInput("foundation", "Foundation"),
        ConceptPriorityInput("later", "Later"),
        ConceptPriorityInput("optional", "Optional", difficulty=5),
    ]
    edges = {"first": ["bridge"], "bridge": ["foundation"], "second": ["later", "foundation"]}
    decisions = prioritize_with_dependencies(reversed(concepts), edges, current_year=2026)
    assert [item.concept_id for item in decisions] == [
        "foundation", "bridge", "first", "later", "second", "optional",
    ]
    assert decisions[0].unlock_count == 3


def test_deep_cycle_returns_reviewable_error() -> None:
    """Reject a long dependency cycle without exhausting the Python call stack."""
    concepts = [ConceptPriorityInput(str(i), str(i)) for i in range(1500)]
    edges = {str(i): [str(i - 1)] for i in range(1, 1500)}
    edges["0"] = ["1499"]
    with pytest.raises(ValueError, match="cycle"):
        prioritize_with_dependencies(concepts, edges, current_year=2026)
    del edges["0"]
    ordered = prioritize_with_dependencies(concepts, edges, current_year=2026)
    assert [d.concept_id for d in ordered] == [str(i) for i in range(1500)]
    assert ordered[0].unlock_count == 1499


def test_indirect_reverse_unit_dependency_fails_through_unnumbered_bridge() -> None:
    """A missing unit label must never conceal a later-unit prerequisite."""
    concepts = [
        ConceptPriorityInput("first", "First", unit_sequence=1),
        ConceptPriorityInput("bridge", "Bridge"),
        ConceptPriorityInput("second", "Second", unit_sequence=2),
    ]
    with pytest.raises(ValueError, match="conflicts with syllabus unit order"):
        prioritize_with_dependencies(concepts, {"first": ["bridge"], "bridge": ["second"]}, current_year=2026)


def test_legacy_budget_splits_oversize_work_without_skipping_day_zero() -> None:
    """Preserve all minutes and metadata when an item exceeds a whole daily budget."""
    items = [{"id": "lab", "minutes": 135}, {"id": "review", "minutes": 45}]
    result = fit_to_daily_budget(items, daily_minutes=60)
    assert [(row["day_offset"], row["id"], row["minutes"]) for row in result] == [
        (0, "lab", 60), (1, "lab", 60), (2, "lab", 15), (2, "review", 45),
    ]
    assert items[0]["minutes"] == 135
