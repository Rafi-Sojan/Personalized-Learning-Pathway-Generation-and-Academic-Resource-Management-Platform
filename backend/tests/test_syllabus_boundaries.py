"""Exercise RVCE syllabus layout boundaries using short, synthetic teaching examples."""

import pytest

from app.services.syllabus_service import (
    extract_course_profile,
    extract_syllabus_facts,
    extract_syllabus_topics,
    select_syllabus_course_section,
)


def test_split_first_unit_before_late_code_belongs_only_to_the_new_course() -> None:
    """Reuse split-heading recognition when finding the start of a late-coded page."""
    book = """[[PAGE 118]]
Course Code: HS114TC
Unit III 5 Hrs
Constitutional rights
Course Outcomes:
[[PAGE 119]]
Unit
– I 9
Hrs
Posture: Standing balance
Unit
– II 9
Hrs
Breathing practice
Course
Outcomes: After completing the course
CO1 Demonstrate
healthy living
Semester: I/II
Course
Code : HS115YL/HS125YL
[[PAGE 120]]
Semester: II
Course Code: ME111DL
Unit I 6 Hrs
Design thinking"""
    previous = select_syllabus_course_section(book, "HS114TC")
    selected = select_syllabus_course_section(book, "HS125YL")
    assert previous and selected
    assert "Posture" not in previous
    assert "Design thinking" not in selected
    assert [(u.label, u.hours, u.source_page) for u in extract_course_profile(selected).units] == [
        ("I", 9, 119), ("II", 9, 119),
    ]
    assert [(t.name, t.unit_sequence, t.source_page) for t in extract_syllabus_topics(selected)] == [
        ("Posture", 1, 119), ("Standing balance", 1, 119), ("Breathing practice", 2, 119),
    ]
    facts = extract_syllabus_facts(selected)
    assert [(f.unit_label, f.hours, f.source_page) for f in facts if f.record_type == "unit"] == [
        ("I", 9, 119), ("II", 9, 119),
    ]
    assert any(f.record_type == "outcome" and f.source_text.startswith("Course Outcomes") for f in facts)


def test_hour_suffix_cannot_borrow_a_number_from_another_page() -> None:
    """Keep a detached hour suffix separate from the previous physical page."""
    source = "[[PAGE 8]]\nUnit I 9\n[[PAGE 9]]\nHrs\nPractice"
    (unit,) = extract_course_profile(source).units
    assert (unit.source_page, unit.hours) == (8, None)


def test_bilingual_unit_labels_preserve_workload_and_exclude_outcomes() -> None:
    """Read the English half of a Kannada unit cell without treating the translation as a topic."""
    source = """[[PAGE 114]]
ಅಧ್ಯಾ ಯ / Unit-I 5 Hrs
Language history
ಅಧ್ಯಾ ಯ / Unit – II 5 Hrs
Poetry
ಕಲಿಕಾ ಫಲಿತಾಂಶಗಳು (Course Outcomes):
After going through this course the student will be able to
CO1 Identify literary forms"""
    assert [(u.label, u.hours, u.source_page) for u in extract_course_profile(source).units] == [
        ("I", 5, 114), ("II", 5, 114),
    ]
    assert [(t.name, t.unit_label) for t in extract_syllabus_topics(source)] == [
        ("Language history", "I"), ("Poetry", "II"),
    ]


@pytest.mark.parametrize("header", ["PART A\nExp.\nNo\nExperiment Description", "LAB EXPERIMENTS", "LABORATORY EXPERIMENTS"])
def test_lab_table_ends_teaching_but_preserves_lab_evidence(header: str) -> None:
    """Do not turn experiments into Unit V concepts or suppress an ordinary Part A."""
    source = (
        "[[PAGE 25]]\nUnit V 9Hrs\nPART A\nActuation: Servo control\n"
        f"{header}\n[[PAGE 26]]\n1. Perform a measurement\nCourse Outcomes:"
    )
    assert [(t.name, t.source_page) for t in extract_syllabus_topics(source)] == [
        ("PART A", 25), ("Actuation", 25), ("Servo control", 25),
    ]
    assert any(
        f.record_type == "lab" and f.source_page == 26 and "measurement" in f.source_text
        for f in extract_syllabus_facts(source)
    )


def test_lab_prose_is_not_a_lab_table_header() -> None:
    """An incidental lab reference cannot turn all remaining lines into lab facts."""
    source = """[[PAGE 121]]
Unit I
Lab experiment assessment, Score
Lab experiments mapped to COs
Measurement uncertainty
Course Outcomes:"""
    assert "Measurement uncertainty" in [t.name for t in extract_syllabus_topics(source)]
    assert all(f.source_text != "Measurement uncertainty" for f in extract_syllabus_facts(source))


def test_plural_rubric_does_not_restart_units_after_assessment_pattern() -> None:
    """Keep performance criteria and rubric unit references out of the teaching sequence."""
    source = """[[PAGE 66]]
Unit III
Choreography
ASSESSMENT AND EV ALUA TION P A TTERN
[[PAGE 67]]
Solo performance score
RUBRICS FOR SEMESTER END EXAMINATION
Unit I Question distribution"""
    assert [t.name for t in extract_syllabus_topics(source)] == ["Choreography"]
    assert [u.label for u in extract_course_profile(source).units] == ["III"]
    assert [f.unit_label for f in extract_syllabus_facts(source) if f.record_type == "unit"] == ["III"]


def test_topics_before_first_colon_keep_their_own_pages() -> None:
    """A later heading must not merge earlier delimited topics or shift their source pages."""
    source = """[[PAGE 13]]
Unit V 8 Hrs
Carbon cycle, water cycle;
[[PAGE 14]]
`
Page | 4
Aerospace Engineering
Climate change
Sustainability: Energy conservation
Department of Biotechnology    Page | 13
Course Outcomes:"""
    assert [(t.name, t.source_page, t.parent_label) for t in extract_syllabus_topics(source)] == [
        ("Carbon cycle", 13, None), ("water cycle", 13, None), ("Climate change", 14, None),
        ("Sustainability", 14, None), ("Energy conservation", 14, "Sustainability"),
    ]
