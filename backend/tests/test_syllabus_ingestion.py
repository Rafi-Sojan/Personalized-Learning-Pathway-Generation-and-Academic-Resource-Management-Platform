import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.syllabus_service import (
    extract_course_profile,
    extract_declared_course_codes,
    extract_prerequisite_candidates,
    extract_syllabus_facts,
    extract_syllabus_topics,
    select_syllabus_course_section,
)
from scripts.smoke_stack import fixture_pdf, register_learner


def test_syllabus_topic_extraction_retains_unit_and_page() -> None:
    """Keep syllabus topic wording and its printed page/unit for source review."""
    topics = extract_syllabus_topics("[[PAGE 7]]\nUNIT III\n1. Linear regression")
    assert len(topics) == 1
    assert topics[0].name == "Linear regression"
    assert topics[0].unit_label == "III"
    assert topics[0].source_page == 7


def test_course_sections_beginning_on_the_same_page_preserve_provenance() -> None:
    """Keep the page reference when a second course starts on a shared PDF page."""
    text = "\n".join([
        "[[PAGE 11]]", "Course code: CS241AT", "Unit I: Discrete Mathematics",
        "Course code: CS344AI", "Unit I: Embedded Systems", "[[PAGE 12]]", "Unit II: Serial Communication",
    ])
    scoped = select_syllabus_course_section(text, "CS344AI")
    assert scoped == "[[PAGE 11]]\nCourse code: CS344AI\nUnit I: Embedded Systems\n[[PAGE 12]]\nUnit II: Serial Communication"
    assert {topic.source_page for topic in extract_syllabus_topics(scoped)} == {11, 12}


def test_year_prefixed_course_code_keeps_the_printed_stream_suffix() -> None:
    """Keep first-year variants distinct when an older code ends with a stream letter."""
    text = "[[PAGE 7]]\nCourse code: 22MA11C\nUnit I: Linear Algebra"
    assert extract_declared_course_codes(text) == {"22MA11C"}
    assert select_syllabus_course_section(text, "22MA11C") == text
    assert select_syllabus_course_section(text, "22MA11B") == ""


def test_course_selection_skips_index_rows_and_unrelated_codes() -> None:
    """Select the declared teaching section even when the course appears first in an index."""
    text = """[[PAGE 6]]
Sl. No. Course Code Course Title Page No.
1 MA231TB Statistics 1
2 CV232TA Environment 3
[[PAGE 10]]
Semester - III
Course Code : MA231TB
Prerequisite: MA211TA
Unit - I 9 Hours
Statistics: Central moments
[[PAGE 12]]
Semester - III
Environmental Science
Course Code : CV232TA
Unit - I 9 Hours
Ecosystems"""
    section = select_syllabus_course_section(text, "MA231TB")
    assert section
    assert [(t.name, t.source_page) for t in extract_syllabus_topics(section)] == [
        ("Statistics", 10), ("Central moments", 10),
    ]
    assert "Environmental Science" not in section
    assert select_syllabus_course_section(text, "MA211TA") == ""


def test_course_with_code_after_teaching_units_owns_that_page_once() -> None:
    """A late PDF header must not duplicate the next course's units in its neighbor."""
    text = """[[PAGE 42]]
Course Code: BT242TC
Unit I 9 Hrs
Professional ethics
Course Outcomes:
[[PAGE 43]]
Reference Books
[[PAGE 44]]
Unit I 8 Hrs
Algorithm design
Unit II 10 Hrs
Graph traversal
Course Outcomes:
Semester: IV
Category: Professional Core
Course Code: CD343AI
[[PAGE 45]]
Reference Books"""
    first = select_syllabus_course_section(text, "BT242TC")
    second = select_syllabus_course_section(text, "CD343AI")
    assert first and second
    assert "Algorithm design" not in first
    assert [(t.name, t.source_page) for t in extract_syllabus_topics(second)] == [
        ("Algorithm design", 44), ("Graph traversal", 44),
    ]


@pytest.mark.parametrize("title_column", ["Course Title", "Name of the Course"])
def test_index_without_course_declarations_cannot_generate_a_course_map(title_column: str) -> None:
    """An index-only upload provides no teaching section even for a code listed there."""
    index = f"[[PAGE 6]]\nSl. No. Course Code {title_column} Page No.\n1 MA231TB Statistics 1"
    assert select_syllabus_course_section(index, "MA231TB") == ""
    assert select_syllabus_course_section(index, "CV232TA") == ""


def test_repeated_code_cell_separator_preserves_wrapped_mechanical_course_header() -> None:
    """The label and value cells may each contribute a colon to a split course header."""
    text = "[[PAGE 21]]\nCourse\nCode:\n: ME234AI CIE Marks: : 100\nUnit I 9 Hrs\nThermodynamics"
    assert extract_declared_course_codes(text) == {"ME234AI"}
    assert select_syllabus_course_section(text, "ME234AI") == text


def test_blank_code_cell_ends_the_preceding_course_section() -> None:
    """An unidentified course in a combined book contributes no teaching to its neighbor."""
    text = """[[PAGE 66]]
Semester: VI
Course Code : CV266TEF CIE : 100 Marks
Unit I 9 Hrs
Structural monitoring
[[PAGE 68]]
Semester: VI
Course Code :   CIE : 100 Marks
Unit I 7 Hrs
Energy storage
[[PAGE 70]]
Semester: VI
Course Code : EC266TEH CIE : 100 Marks
Unit I 9 Hrs
Human machine interfaces"""
    section = select_syllabus_course_section(text, "CV266TEF")
    assert section
    assert [t.name for t in extract_syllabus_topics(section)] == ["Structural monitoring"]


def test_new_course_on_continuation_page_keeps_previous_courses_last_unit() -> None:
    """Both courses retain their own teaching lines when a page changes subjects."""
    text = """[[PAGE 11]]
Course Code: CS241AT
Unit I
Set theory
[[PAGE 12]]
Unit II
Graph theory
Semester: IV
Course Code: CS344AI
Unit I
Embedded systems"""
    previous = select_syllabus_course_section(text, "CS241AT")
    current = select_syllabus_course_section(text, "CS344AI")
    assert previous and current
    assert [(t.name, t.source_page) for t in extract_syllabus_topics(previous)] == [
        ("Set theory", 11), ("Graph theory", 12),
    ]
    assert [(t.name, t.source_page) for t in extract_syllabus_topics(current)] == [("Embedded systems", 12)]


def test_rubric_unit_references_do_not_reopen_teaching_content() -> None:
    """Keep the graphics exam blueprint out of teaching units, hours, topics and unit facts."""
    text = """[[PAGE 66]]
Unit I 12 Hrs
Sketching
Unit II 9 Hrs
Projection of solids
Course Outcomes:
[[PAGE 67]]
RUBRIC FOR SEMESTER END EXAMINATION
Unit I One question on sketching
Unit II Question on projection"""
    assert [(u.label, u.hours) for u in extract_course_profile(text).units] == [("I", 12), ("II", 9)]
    assert [t.name for t in extract_syllabus_topics(text)] == ["Sketching", "Projection of solids"]
    facts = extract_syllabus_facts(text)
    assert [f.source_page for f in facts if f.record_type == "unit"] == [66, 66]
    assert [(f.source_page, f.unit_label) for f in facts if f.record_type == "assessment" and f.source_text.startswith("Unit")] == [
        (67, "I"), (67, "II"),
    ]


def test_unitless_teaching_stops_before_references_and_rubric() -> None:
    """A practical syllabus with no unit headings still has a teaching-content boundary."""
    text = "[[PAGE 72]]\n1. Circuit design\nReference Books\n1. A handbook of electronics\nRUBRIC FOR EXAMINATION\nLab report"
    assert [t.name for t in extract_syllabus_topics(text)] == ["Circuit design"]


def test_programming_and_numbered_technical_terms_keep_printed_wording() -> None:
    """Retain programming headings, technical digits and physical pages while dropping footers."""
    text = """[[PAGE 65]]
Unit I 6 Hrs
Introduction to C: Structure of a C program, C tokens
Program Design Tools: Algorithms, flowcharts
Professional Core Courses Page 59
[[PAGE 66]]
Unit II 9 Hrs
Drawing: 2D drawing practice, 3D drawing practice, 2.5D machining, 3-phase motor
Course Outcomes:"""
    assert [(t.name, t.parent_label, t.source_page) for t in extract_syllabus_topics(text)] == [
        ("Introduction to C", None, 65), ("Structure of a C program", "Introduction to C", 65),
        ("C tokens", "Introduction to C", 65), ("Program Design Tools", None, 65),
        ("Algorithms", "Program Design Tools", 65), ("flowcharts", "Program Design Tools", 65),
        ("Drawing", None, 66), ("2D drawing practice", "Drawing", 66),
        ("3D drawing practice", "Drawing", 66), ("2.5D machining", "Drawing", 66),
        ("3-phase motor", "Drawing", 66),
    ]


def test_syllabus_map_rejects_overflow_before_creating_partial_records() -> None:
    """Surface the topic limit before later units can disappear from a persisted map."""
    with TestClient(app) as client:
        headers = register_learner(client)
        course = client.post("/api/v1/courses", headers=headers, json={"code": "LIMIT", "title": "Large syllabus"})
        assert course.status_code == 201, course.text
        scope = {"course_id": course.json()["id"]}
        source_lines = ["UNIT I", *(f"Topic Detail Alpha {number:03d}" for number in range(1, 306)), "UNIT II", "Final Unit Topic"]
        upload = client.post(
            "/api/v1/syllabus/sources/upload", headers=headers, params=scope,
            files={"file": ("large-syllabus.pdf", fixture_pdf(*source_lines), "application/pdf")},
        )
        assert upload.status_code == 201, upload.text
        source_path = f"/api/v1/syllabus/sources/{upload.json()['id']}"
        assert client.post(f"{source_path}/process", headers=headers).status_code == 200
        response = client.post(f"{source_path}/generate-map", headers=headers)
        assert response.status_code == 422, response.text
        assert "exceeds 300 topics" in response.json()["detail"]
        assert client.get("/api/v1/syllabus/records", headers=headers, params=scope).json() == []


def test_rvce_2022_inline_unit_and_colon_subtopics() -> None:
    """Parse RVCE 2022 inline unit-hour headings and wrapped comma topic lists."""
    text = "[[PAGE 21]]\nUnit-I 09 Hrs.\nIntroduction:\nData Structure, Classifications of Data Structures\nPointers:\nPointer Declaration, Address of Operator\nUnit � II 09 Hrs.\nStacks and Queues:"
    topics = extract_syllabus_topics(text)
    assert topics[0].name == "Introduction"
    assert topics[0].unit_label == "I"
    assert topics[0].unit_hours == 9
    assert topics[1].name == "Data Structure"
    assert topics[1].record_type == "subtopic"
    assert topics[1].parent_label == "Introduction"
    assert topics[-1].unit_label == "II"


def test_labeled_syllabus_facts_remain_distinct_from_map_topics() -> None:
    """Retain outcomes and assessment policy as facts rather than concept nodes."""
    facts = extract_syllabus_facts("[[PAGE 2]]\nUnit I: Foundations 09 Hrs.\nCourse Outcomes: CO1 Apply algorithms\nCIE assessment: Quiz and descriptive test")
    assert [(fact.record_type, fact.source_page, fact.unit_label) for fact in facts] == [
        ("unit", 2, "I"),
        ("outcome", 2, "I"),
        ("assessment", 2, "I"),
    ]


def test_prerequisite_candidates_require_explicit_syllabus_language() -> None:
    """Avoid proposing topic dependencies from adjacent syllabus topics alone."""
    candidates = extract_prerequisite_candidates("[[PAGE 8]]\nBayesian Networks requires Probability")
    assert len(candidates) == 1
    assert candidates[0].concept_name == "Bayesian Networks"
    assert candidates[0].prerequisite_name == "Probability"
    assert candidates[0].source_page == 8
    assert extract_prerequisite_candidates("[[PAGE 8]]\nProbability, Bayesian Networks") == []


def test_combined_scheme_is_scoped_to_the_selected_course_code() -> None:
    """Prevent one course map from absorbing units from adjacent RVCE subjects."""
    text = "[[PAGE 4]]\nCourse Code: AI233AI CIE: 100\nUnit-I 09 Hrs.\nData Structures\nCourse Code: AI234AI CIE: 100\nUnit-I 09 Hrs.\nCyber Physical Systems"
    selected = select_syllabus_course_section(text, "AI234AI")
    assert selected is not None
    topics = extract_syllabus_topics(selected)
    assert any(topic.name == "Cyber Physical Systems" for topic in topics)
    assert all(topic.name != "Data Structures" for topic in topics)
    assert select_syllabus_course_section(text, "AI235AT") == ""


def test_combined_scheme_accepts_wrapped_alias_course_codes() -> None:
    """Select a shared first-year course section through either printed alias."""
    text = """[[PAGE 4]]
Course
Code: CI125AIA / AI125AIA
Unit-I 09 Hrs.
Python Fundamentals
Course Code: MA211TA
Unit-I 09 Hrs.
Calculus
"""
    selected = select_syllabus_course_section(text, "AI125AIA")
    assert selected is not None
    assert "Python Fundamentals" in selected
    assert "Calculus" not in selected


def test_wrapped_unit_prose_becomes_a_heading_and_child_hierarchy() -> None:
    """Keep bold-style colon headings separate from wrapped comma-delimited subtopics."""
    text = """[[PAGE 16]]
Course Code: AI253IA CIE: 100
Unit-I 09 Hrs.
Neural Networks: Models of neurons, Network architectures. Learning Processes:
Supervised learning, Unsupervised learning
Unit-II 09 Hrs.
Convolutional Networks: Padding, Strides, Training: Loss functions, Regularization, Example: CNN classifier
Course Outcomes: CO1 Apply neural models
RUBRIC FOR SEMESTER END EXAMINATION
PART A 20 MARKS
"""
    topics = extract_syllabus_topics(text)
    assert [topic.name for topic in topics if topic.record_type == "topic"] == ["Neural Networks", "Learning Processes", "Convolutional Networks"]
    assert any(topic.name == "Training" and topic.parent_label == "Convolutional Networks" for topic in topics)
    assert any(topic.name == "CNN classifier" and topic.parent_label == "Convolutional Networks" for topic in topics)
    assert all(topic.name != "Example" for topic in topics)
    assert all("MARKS" not in topic.name.upper() and not topic.name.startswith("CO1") for topic in topics)


def test_declared_course_code_detection_uses_institutional_code_shapes() -> None:
    """Detect printed RVCE identities without mistaking IPv6 or CO labels for course codes."""
    text = "Course Code : AI253IA\nComputer Networks(21CS45)\nIPv6\nCO1"
    assert extract_declared_course_codes(text) == {"AI253IA", "21CS45"}


def test_wrapped_topic_uses_its_actual_start_page_and_joins_split_words() -> None:
    """Track child offsets across pages before repairing a printed line break."""
    text = """[[PAGE 16]]
UNIT III 09 Hrs.
Multivariable Calculus: Functions of several variables,
[[PAGE 17]]
com-
posite functions and chain rule, total derivatives.
"""
    topics = extract_syllabus_topics(text)
    assert [(topic.name, topic.source_page, topic.unit_label) for topic in topics] == [
        ("Multivariable Calculus", 16, "III"),
        ("Functions of several variables", 16, "III"),
        ("composite functions and chain rule", 17, "III"),
        ("total derivatives", 17, "III"),
    ]
    assert topics[2].parent_label == "Multivariable Calculus"


def test_course_profile_retains_aliases_modalities_units_and_cie_scope() -> None:
    """Extract reviewable planning facts without collapsing alias codes or assessment scope."""
    text = """[[PAGE 11]]
Course Code: CI125AIA / AI125AIA
Category: Professional Core
Credits L:T:P: 2:0:1
Total Hours: 30L + 30P + 30EL
CIE: 50 Marks SEE: 50 Marks
CIE Assessment: Quiz and tests
Unit-I Python Fundamentals 09 Hrs.
Variables and control flow
Unit-II Applied Python (For CIE Only) 06 Hrs.
Functions and files
PART B
Course Outcomes:
CO1 Develop Python programs for engineering problems.
"""
    profile = extract_course_profile(text, "CI125AIA", "Python Programming")
    assert set(profile.course_codes) == {"AI125AIA", "CI125AIA"}
    assert profile.course_type == "programming"
    assert profile.category == "Professional Core"
    assert profile.credit_allocation == {"lecture": 2.0, "tutorial": 0.0, "practical": 1.0}
    assert profile.modality_hours == {"lecture": 30.0, "tutorial": 0.0, "practical": 30.0, "experiential": 30.0}
    assert [(unit.sequence, unit.label, unit.assessment_scope) for unit in profile.units] == [
        (1, "I", "both"),
        (2, "II", "cie_only"),
    ]
    assert profile.assessment_format == "unitwise_theory"
    assert {"quiz", "test"}.issubset(profile.assessment_components)
    assert profile.cie_marks == "50"
    assert profile.see_marks == "50"
    assert profile.course_outcomes == ("CO1 Develop Python programs for engineering problems.",)


def test_course_profile_flags_workload_that_needs_academic_review() -> None:
    """Keep source inconsistencies visible instead of silently normalizing the syllabus book."""
    text = """Course Code: HS115YL
Credits L:T:P: 2:0:1
Total Hours: 30P
Unit-I Foundations 09 Hrs.
Unit-II Practice 09 Hrs.
Unit-III Demonstration 09 Hrs.
"""
    profile = extract_course_profile(text, "HS115YL", "Yoga")
    assert profile.course_type == "health_practice"
    assert any("does not reconcile" in issue for issue in profile.issues)
    assert any("unusually low" in issue for issue in profile.issues)


def test_total_hours_keep_wrapped_parenthesized_modalities() -> None:
    """Retain the full graphics workload when a PDF wraps the practical component."""
    text = """Course Code: ME112GL/ME122GL
Category: Professional Core
Credits: L:T:P : 1:0:2
Total Hours : 15(T)+
60 (P) SEE Duration : 03 Hours
Unit I 12 Hrs"""
    assert extract_course_profile(text).modality_hours == {
        "lecture": 0.0, "tutorial": 15.0, "practical": 60.0, "experiential": 0.0,
    }


@pytest.mark.parametrize("separator", [" : ", "\n: "])
def test_pedagogical_hours_preserve_printed_evidence_for_profile_review(separator: str) -> None:
    """Keep the four-column source and its page available without assigning S to a modality."""
    text = (
        "[[PAGE 9]]\nCourse Code: MA231TB\n[[PAGE 10]]\n"
        f"Pedagogical Hours (L:T:P:S){separator}45:30:0:45 CIE Duration : 2 Hours\n"
        "Unit I 9 Hours\nStatistics"
    )
    profile = extract_course_profile(text)
    evidence = [issue for issue in profile.to_dict()["issues"] if "L:T:P:S" in issue]
    assert len(evidence) == 1
    assert "45:30:0:45" in evidence[0] and "page 10" in evidence[0]
    assert "CIE Duration" not in evidence[0]
    assert not any(profile.modality_hours.values())
    assert profile.units[0].hours == 9


def test_pedagogical_hours_do_not_borrow_the_next_pages_values() -> None:
    """Keep a detached label reviewable while preserving independently labeled modality hours."""
    text = (
        "[[PAGE 4]]\nPedagogical Hours (L:T:P:S) :\n"
        "[[PAGE 5]]\n0:0:30:15\nTotal Hours: 30P\nUnit I 9 Hrs"
    )
    profile = extract_course_profile(text)
    assert any("L:T:P:S" in issue and "page 4" in issue for issue in profile.issues)
    assert all("0:0:30:15" not in issue for issue in profile.issues)
    assert profile.modality_hours == {"lecture": 0, "tutorial": 0, "practical": 30, "experiential": 0}


def test_topic_extraction_assigns_monotonic_unit_sequence() -> None:
    """Provide a machine-safe source order even when printed labels use mixed styles."""
    topics = extract_syllabus_topics("UNIT I 09 Hrs.\nBasics\nMODULE 2 06 Hrs.\nApplications")
    assert [(topic.name, topic.unit_sequence) for topic in topics] == [("Basics", 1), ("Applications", 2)]


def test_syllabus_topic_extraction_keeps_parenthesized_unit_hours_out_of_topic_titles() -> None:
    """Recognize common PDF unit-hour punctuation without leaking it into map nodes."""
    topics = extract_syllabus_topics("Unit III: Multiple Integrals (09 Hrs.)\nDouble integrals")
    assert [(topic.name, topic.unit_label, topic.unit_hours) for topic in topics] == [
        ("Multiple Integrals", "III", 9.0),
        ("Double integrals", "III", 9.0),
    ]


@pytest.mark.parametrize(
    ("heading", "expected_label", "expected_title", "expected_hours"),
    [
        ("Unit I: (09 Hrs.)", "I", "", 9.0),
        ("MODULE 2: Applications (06 Hours)", "2", "Applications", 6.0),
        ("CHAPTER-III. Graph Theory 9 Hrs.", "III", "Graph Theory", 9.0),
        ("Unit V : Statistics - 09 Hrs.", "V", "Statistics", 9.0),
    ],
)
def test_syllabus_topic_extraction_handles_common_unit_heading_variants(
    heading: str,
    expected_label: str,
    expected_title: str,
    expected_hours: float,
) -> None:
    """Accept PDF punctuation variants while preserving a stable printed unit label."""
    topics = extract_syllabus_topics(f"{heading}\nCore topic")
    assert all(topic.unit_label == expected_label and topic.unit_hours == expected_hours for topic in topics)
    assert [topic.name for topic in topics] == ([expected_title] if expected_title else []) + ["Core topic"]


@pytest.mark.parametrize(
    ("heading", "expected_label", "expected_title", "expected_hours"),
    [
        ("MODULE\n2: Applications\n(06 Hours)", "2", "Applications", 6.0),
        ("CHAPTER\nIII. Graph Theory\n9 Hrs.", "III", "Graph Theory", 9.0),
        ("UNIT-I\n09 Hrs.", "I", "", 9.0),
    ],
)
def test_syllabus_topic_extraction_coalesces_split_module_and_chapter_headings(
    heading: str,
    expected_label: str,
    expected_title: str,
    expected_hours: float,
) -> None:
    """Recover a unit identity when PDF text splits a MODULE or CHAPTER label across lines."""
    text = f"[[PAGE 12]]\n{heading}\nCore topic"
    topics = extract_syllabus_topics(text)
    profile = extract_course_profile(text)

    expected_topics = [expected_title, "Core topic"] if expected_title else ["Core topic"]
    assert [(topic.name, topic.unit_label, topic.unit_hours, topic.source_page) for topic in topics] == [
        (name, expected_label, expected_hours, 12) for name in expected_topics
    ]
    assert [(unit.label, unit.title, unit.hours, unit.source_page) for unit in profile.units] == [
        (expected_label, expected_title, expected_hours, 12),
    ]


def test_bare_unit_headings_preserve_the_first_topics_and_next_unit() -> None:
    """Keep teaching lines independent when no printed hours cell follows the unit label."""
    text = """[[PAGE 2]]
Unit-I
Matrices
Unit circle
Eigenvalues
Unit-II
Differential equations
"""
    topics = extract_syllabus_topics(text)
    assert [(topic.unit_label, topic.name) for topic in topics] == [
        ("I", "Matrices"),
        ("I", "Unit circle"),
        ("I", "Eigenvalues"),
        ("II", "Differential equations"),
    ]
    assert [(unit.label, unit.title, unit.hours) for unit in extract_course_profile(text).units] == [
        ("I", "", None),
        ("II", "", None),
    ]


def test_repeated_unit_heading_continues_the_existing_unit_without_a_synthetic_topic() -> None:
    """Keep a page-break continuation in one source unit and omit its decoration label."""
    text = """[[PAGE 1]]
Unit I: Matrices 09 Hrs.
Rank and echelon form;
[[PAGE 2]]
Unit I (continued)
Eigenvalues and eigenvectors
[[PAGE 3]]
Unit II: Differential Calculus 09 Hrs.
Polar curves
"""
    topics = extract_syllabus_topics(text)
    assert [(topic.name, topic.unit_label, topic.unit_sequence, topic.source_page) for topic in topics] == [
        ("Matrices", "I", 1, 1),
        ("Rank and echelon form", "I", 1, 1),
        ("Eigenvalues and eigenvectors", "I", 1, 2),
        ("Differential Calculus", "II", 2, 3),
        ("Polar curves", "II", 2, 3),
    ]
    profile = extract_course_profile(text)
    assert [(unit.sequence, unit.label, unit.title, unit.hours) for unit in profile.units] == [
        (1, "I", "Matrices", 9.0),
        (2, "II", "Differential Calculus", 9.0),
    ]


@pytest.mark.parametrize(
    ("code", "title", "extra", "expected"),
    [
        ("MA211TA", "Engineering Mathematics", "", "numerical_theory"),
        ("HS115YL", "Yoga", "", "health_practice"),
        ("CI125AIA", "Python Programming", "", "programming"),
        ("ME115EG", "Computer Aided Engineering Graphics", "", "cad"),
        ("HS115EN", "Communicative English", "", "language"),
        ("HS115IC", "Indian Constitution", "", "objective_hss"),
        ("ID115IL", "Idea Lab", "", "project"),
        ("PH115TP", "Engineering Physics", "Credits L:T:P: 2:0:1", "theory_lab"),
        ("HS115HU", "Humanities", "", "theory"),
    ],
)
def test_course_profile_classifies_supported_rvce_activity_models(
    code: str,
    title: str,
    extra: str,
    expected: str,
) -> None:
    """Route explicit RVCE title/code/practical evidence to the supported activity template."""
    profile = extract_course_profile(f"Course Code: {code}\n{extra}\nUnit-I Foundations 09 Hrs.", code, title)
    assert profile.course_type == expected
