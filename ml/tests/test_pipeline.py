from ml.graph.dependency_graph import topological_order
from ml.scheduling.roadmap_scheduler import schedule
from ml.evaluation.benchmark import evaluate_cases
from ml.concept_mapping.semantic_matcher import topic_similarity
from ml.preprocessing.question_parser import parse_question_records, parse_questions
from ml.preprocessing.rvce_catalog import load_rvce_catalog


def test_graph_order() -> None:
    """Ensure dependency ordering places prerequisite concepts before dependents."""
    ordered = topological_order({"functions": ["control-flow"], "control-flow": ["variables"], "variables": []})
    assert ordered == ["variables", "control-flow", "functions"]


def test_schedule() -> None:
    """Ensure scheduling assigns one dated study block to each concept."""
    assert schedule([{"id": "a", "difficulty": 1}])[0]["minutes"] > 0


def test_evaluation_benchmark() -> None:
    """Check deterministic benchmark evaluation reports the expected metric fields."""
    result = evaluate_cases([{"mapping": {"predicted": ["a"], "expected": ["a"]}, "roadmap": {"completed": 1, "planned": 2}, "ranking": {"recommended": ["a"], "relevant": ["a"]}, "historical_ranking": {"recommended": ["a"], "relevant": ["a"]}}])
    assert result["mapping_precision"] == 1.0
    assert result["roadmap_completion_rate"] == 0.5
    assert result["ranking_hit_rate"] == 1.0
    assert result["historical_ranking_hit_rate"] == 1.0


def test_question_parser_handles_numbered_exam_text() -> None:
    """Ensure numbered exam prompts are split into clean individual questions."""
    questions = parse_questions("1. Define a variable.\n2) Explain functions.\n\n3. Describe control flow.")
    assert questions == ["Define a variable.", "Explain functions.", "Describe control flow."]


def test_question_parser_retains_page_number_subpart_marks_and_part() -> None:
    """Keep source coordinates and printed question metadata for later human review."""
    text = "PART A\n[[PAGE 2]]\n1. Define a variable. (2 marks)\nPART B\n[[PAGE 4]]\n2(a) Explain control flow. [10 marks]"
    records = parse_question_records(text, part_a_is_quiz=True)
    assert [(row.question_number, row.subpart, row.marks, row.source_page) for row in records] == [("1", None, 2.0, 2), ("2", "a", 10.0, 4)]
    assert [row.question_kind for row in records] == ["quiz", "main"]
    assert [row.question_kind for row in parse_question_records(text)] == ["main", "main"]


def test_question_parser_excludes_solutions_and_handles_rvce_table_numbering() -> None:
    """Parse mixed CIE/SEE numbering while excluding answer-scheme continuation pages."""
    text = """[[PAGE 1]]
CIE 2 : Question Paper
Sl.no. Part A Marks BT CO
1 What is routing? 02 L1 CO1
Part B
1a Explain shortest paths. 08 L2 CO1
[[PAGE 2]]
Scheme and Solution
1 Routing is path selection. 02
[[PAGE 3]]
1a This answer continues on another page.
[[PAGE 4]]
IV Semester B. E. Regular/ Supplementary Examinations Oct-2025
Instructions to candidates:
1. Answer all questions from Part A.
PART-A
1 1.1 Define a protocol. 01
PART-B
2 a Explain reliable delivery. 08
b Compare two approaches. 08
"""
    records = parse_question_records(text, part_a_is_quiz=True)
    assert [(row.source_page, row.question_number, row.subpart) for row in records] == [(1, "1", None), (1, "1", "a"), (4, "1.1", None), (4, "2", "a"), (4, "2", "b")]
    assert [row.question_kind for row in records] == ["quiz", "main", "quiz", "main", "main"]
    assert [row.assessment_type for row in records] == ["test", "test", "see", "see", "see"]
    assert [row.marks for row in records] == [2.0, 8.0, 1.0, 8.0, 8.0]


def test_question_parser_excludes_cie_prefixed_solution_pages() -> None:
    """Keep a CIE-numbered answer scheme and its continuation out of the question archive."""
    text = """[[PAGE 14]]
CIE III: Question Paper
Part B
1a Explain routing. (4 marks)
[[PAGE 15]]
Computer Networks
CIE III Scheme and Solution
1a The first answer starts here.
[[PAGE 16]]
2. A numbered explanation continues the answer scheme.
[[PAGE 17]]
I Semester B. E. Examinations
Part A
1.1 Define a network. (2 marks)
"""
    records = parse_question_records(text, part_a_is_quiz=True)
    assert [(q.source_page, q.paper_part, q.assessment_type, q.question_kind) for q in records] == [
        (14, "B", "test", "main"),
        (17, "A", "see", "quiz"),
    ]


def test_question_parser_excludes_scrutiny_forms_and_inline_solution_mastheads() -> None:
    """Exclude approval rows and answer pages while resuming at the next real exam."""
    text = """[[PAGE 1]]
CIE I Question Paper
Part B
1 a. Explain the scheme of evaluation used by the compiler. (4 marks)
b) Compare the two phases. (6 marks)
[[PAGE 2]]
1 The question paper adequately covers the prescribed syllabus contents.
2 The question paper is in line with the recommended pattern.
SCRUTINY & EVALUATION OF CIE QUESTION PAPER
[[PAGE 3]]
Part B
Sem III Semester CIE – I (Scheme & Solution)
1 a. The procedure starts here.
[[PAGE 4]]
CIE II Question Paper
Q.No Part A Marks BT CO
1 Define lexical analysis. (2 marks)
"""
    rows = parse_question_records(text, part_a_is_quiz=True)
    assert [(q.source_page, q.paper_part, q.question_number, q.subpart, q.marks) for q in rows] == [
        (1, "B", "1", "a", 4), (1, "B", "1", "b", 6), (4, "A", "1", None, 2),
    ]


def test_question_parser_keeps_cross_page_continuations_with_the_first_source_page() -> None:
    """Join a question continued on the next page without moving its provenance."""
    text = """[[PAGE 1]]
PART B
1. Explain the advantages of a dependency graph
[[PAGE 2]]
for planning a study roadmap. (10 marks)
2. Define a topological ordering. (5 marks)
"""
    records = parse_question_records(text)
    assert [(record.question_number, record.source_page, record.marks) for record in records] == [
        ("1", 1, 10.0),
        ("2", 2, 5.0),
    ]
    assert records[0].prompt == "Explain the advantages of a dependency graph for planning a study roadmap."


def test_question_parser_keeps_lettered_instructions_inside_a_shared_mark_row() -> None:
    """Keep an internal list with its printed question until that row's marks are assigned."""
    rows = parse_question_records("""[[PAGE 1]]
PART B
5a Design a program with these controls.
a) Rotate with the mouse.
b) Translate with the left and right arrow keys.
c) Scale with the middle button. (10 marks)
5b Explain the polygon clipping algorithm. (6 marks)
""")
    assert [(row.question_number, row.subpart, row.marks) for row in rows] == [("5", "a", 10), ("5", "b", 6)]
    assert "Translate with the left and right arrow keys" in rows[0].prompt


def test_ocr_option_keeps_missing_numbers_pending_and_reads_dated_see_title() -> None:
    """Recognize damaged SEE header text and keep unanchored alternatives separate."""
    rows = parse_question_records("""[[PAGE 1]]
COLLEGE OF ENGINEERING
ester GB. E. Regular Examinations Sept/Oct – 2024
PART B
3a Design a synchronous counter. (8 marks)
OR |
Design a four-bit shift register.
b Describe the operating modes. (6 marks)
5a Implement a binary multiplier. (8 marks)
""", plain_pages={1})
    assert [(row.question_number, row.subpart, row.assessment_type, row.marks) for row in rows] == [
        ("3", "a", "see", 8), (None, None, "see", None), (None, "b", "see", 6), ("5", "a", "see", 8),
    ]
    assert all(row.source_page == 1 for row in rows)
    assert [row.source_extraction_partial for row in rows] == [False, True, True, False]


def test_question_parser_reads_rvce_table_mastheads_across_assessments() -> None:
    """Keep ordinary CIE, SEE and improvement CIE rows in their printed assessments."""
    text = """[[PAGE 1]]
Course code: MA211TC
CIE-2 Maximum marks: 10+50
PART A
1.1 Find the derivative. (2 marks)
[[PAGE 2]]
I Semester B. E. Regular/ Supplementary Examinations
PART B
2a Solve a system of equations. (5 marks)
[[PAGE 3]]
Date 02/01/2025 Improvement CIE (Quiz & Test) Maximum Marks 10+50 Course Code MA211TC
PART A
1. Find the Jacobian. (2 marks)
"""
    records = parse_question_records(text, part_a_is_quiz=True)
    assert [(q.source_page, q.assessment_type, q.question_kind) for q in records] == [
        (1, "test", "quiz"),
        (2, "see", "main"),
        (3, "test", "quiz"),
    ]


def test_layout_reattaches_scored_prompt_to_displaced_part_b_label() -> None:
    """A scored prompt and a following sibling corroborate the displaced row label."""
    rows = [
        "Course code: TEST101",
        "CIE-2 Maximum marks: 50",
        "PART B",
        "2      Evaluate the integral.".ljust(80) + "10  2  3",
        "3      Show the working.".ljust(80) + "10  2  3",
        "       Prove the identity.".ljust(80) + " 5  2  3",
        "4a",
        " " * 84 + "3",
        "4b     State the theorem.".ljust(80) + " 5  2  3",
    ]
    records = parse_question_records("[[PAGE 1]]\n" + "\n".join(rows), table_layout=True)
    assert [(q.question_number, q.subpart, q.prompt, q.marks) for q in records] == [
        ("2", None, "Evaluate the integral.", 10.0),
        ("3", None, "Show the working.", 10.0),
        ("4", "a", "Prove the identity.", 5.0),
        ("4", "b", "State the theorem.", 5.0),
    ]

    rows[-1] = rows[-1].replace("4b", "5b")
    records = parse_question_records("[[PAGE 1]]\n" + "\n".join(rows), table_layout=True)
    assert all((q.question_number, q.subpart) != ("4", "a") for q in records)


def test_see_table_marks_follow_the_prompt_on_its_source_page() -> None:
    """Recover one aligned mark triplet and leave competing or cross-page values unresolved."""
    rows = [
        "[[PAGE 1]]",
        "Semester End Examination",
        "PART B",
        "1a     Explain the algorithm.",
        "       Show intermediate steps.".ljust(80) + "08  2  3",
        "1b     Compare the alternatives.".ljust(80) + "04  2  3",
        "       Justify the choice.".ljust(80) + "07  3  1",
        "2a     Analyse the upper bound.",
        "[[PAGE 2]]",
        "       and state the assumptions.".ljust(80) + "09  2  3",
        "2b     Describe the worst case.",
        " " * 80 + "06  2  3",
        "3a     Give an example.".ljust(80) + "08  2  3",
        "B T-Blooms Taxonomy",
        "3b     This is a rubric footnote.",
    ]
    records = parse_question_records("\n".join(rows), table_layout=True)
    assert [(q.question_number, q.subpart, q.source_page, q.marks) for q in records] == [
        ("1", "a", 1, 8.0),
        ("1", "b", 1, None),
        ("2", "a", 1, None),
        ("2", "b", 2, 6.0),
        ("3", "a", 2, 8.0),
    ]
    assert records[0].prompt == "Explain the algorithm. Show intermediate steps."
    assert records[2].prompt == "Analyse the upper bound. and state the assumptions."


def test_unnumbered_questions_cannot_reintroduce_filtered_solution_pages() -> None:
    """Fall back to OCR paragraphs only on eligible pages while retaining source provenance."""
    text = """[[PAGE 1]]
CIE 1 Question Paper
PART A
Describe binary search in one sentence.
[[PAGE 2]]
CIE 1 - Scheme and Solutions
Model answer on the excluded page.
[[PAGE 3]]
More nominally readable marking guidance.
[[PAGE 4]]
CIE 2 Question Paper
PART B
Explain why some schedules are infeasible.
"""
    records = parse_question_records(text, part_a_is_quiz=True)
    assert [(q.source_page, q.assessment_type, q.question_kind, q.prompt) for q in records] == [
        (1, "test", "quiz", "Describe binary search in one sentence."),
        (4, "test", "main", "Explain why some schedules are infeasible."),
    ]


def test_question_parser_snapshots_assessment_when_a_question_starts() -> None:
    """Ignore repeated assessment headers while keeping cross-page CIE provenance."""
    text = """[[PAGE 1]]
CIE 1 : Question Paper
PART B
1. Explain the benefits of a dependency graph
[[PAGE 2]]
Semester End Examination header repeated by the PDF text layer
for constructing a study roadmap. (10 marks)
"""
    records = parse_question_records(text)
    assert len(records) == 1
    assert records[0].assessment_type == "test"
    assert records[0].source_page == 1
    assert records[0].prompt == "Explain the benefits of a dependency graph for constructing a study roadmap."


def test_question_parser_ignores_a_repeated_same_part_heading_on_continuation_page() -> None:
    """Keep a prompt intact when a PDF repeats the Part B heading after a page break."""
    text = """[[PAGE 1]]
PART B
1. Explain the first half of the algorithm
[[PAGE 2]]
PART B
and analyse its correctness. (10 marks)
"""
    records = parse_question_records(text)
    assert [(record.question_number, record.source_page, record.marks) for record in records] == [("1", 1, 10.0)]
    assert records[0].prompt == "Explain the first half of the algorithm and analyse its correctness."


def test_question_parser_ignores_a_repeated_same_cie_paper_header_on_continuation_page() -> None:
    """Keep an open question intact when a continuation page repeats the same CIE paper masthead."""
    text = """[[PAGE 1]]
CIE I: Question Paper
PART B
1. Explain the first half of the algorithm
[[PAGE 2]]
CIE 1: Question Paper
PART B
and discuss its correctness. (10 marks)
2. Define a topological order. (5 marks)
"""
    records = parse_question_records(text)
    assert [(record.question_number, record.source_page, record.marks, record.assessment_type) for record in records] == [
        ("1", 1, 10.0, "test"),
        ("2", 2, 5.0, "test"),
    ]
    assert records[0].prompt == "Explain the first half of the algorithm and discuss its correctness."


def test_question_parser_treats_a_different_cie_number_as_a_new_paper_boundary() -> None:
    """Avoid merging an adjacent CIE 2 paper into an unfinished CIE 1 question."""
    text = """[[PAGE 1]]
CIE 1: Question Paper
PART B
1. Explain the first assessment topic.
[[PAGE 2]]
CIE 2: Question Paper
PART B
1. Explain the second assessment topic. (10 marks)
"""
    records = parse_question_records(text)
    assert [(record.question_number, record.source_page, record.marks, record.assessment_type) for record in records] == [
        ("1", 1, None, "test"),
        ("1", 2, 10.0, "test"),
    ]
    assert [record.prompt for record in records] == [
        "Explain the first assessment topic.",
        "Explain the second assessment topic.",
    ]


def test_question_parser_does_not_discard_a_question_that_mentions_a_scheme() -> None:
    """Require a solution-page heading instead of rejecting ordinary question wording."""
    records = parse_question_records("PART B\n1. Explain the scheme of evaluation used for a study roadmap. (10 marks)")
    assert [(record.question_number, record.marks) for record in records] == [("1", 10.0)]
    assert records[0].prompt == "Explain the scheme of evaluation used for a study roadmap."


def test_question_parser_does_not_treat_late_model_answer_prose_as_a_solution_page() -> None:
    """Preserve a question continuation that begins with words also used by a solution-page heading."""
    records = parse_question_records(
        "PART B\n1. Explain how a grading rubric improves feedback.\nModel answers should justify the selected criteria. (10 marks)"
    )
    assert [(record.question_number, record.marks) for record in records] == [("1", 10.0)]
    assert records[0].prompt == "Explain how a grading rubric improves feedback. Model answers should justify the selected criteria."


def test_question_parser_does_not_carry_a_part_a_number_into_part_b() -> None:
    """Reject an orphaned subpart instead of assigning it to the preceding section's number."""
    records = parse_question_records("PART A\n1. Define a graph.\nPART B\na Explain graph traversal.\n1. Explain graph search.")
    assert [(record.paper_part, record.question_number, record.subpart) for record in records] == [
        ("A", "1", None),
        ("B", "1", None),
    ]
    assert all("traversal" not in record.prompt for record in records)


def test_positional_question_parser_rejoins_corroborated_ocr_subpart_and_marks() -> None:
    """Recognize `(6)` as `(b)` after the same question's `a` and accept skewed marks with aligned BT and CO."""
    text = "\n".join([
        "[[PAGE 2]]", "CIE 1: Question Paper", "PART B",
        "1a  Outline the algorithm.".ljust(90) + "04   2   1",
        "1(6)  Justify its invariant.".ljust(75) + "06                  3   2",
        "2   State the worst-case time.".ljust(90) + "08   3   2",
        "3   Explain the memory bounds.".ljust(90) + "10   3   2",
    ])
    records = parse_question_records(text, table_layout=True)
    assert [(record.question_number, record.subpart, record.marks) for record in records] == [
        ("1", "a", 4), ("1", "b", 6), ("2", None, 8), ("3", None, 10),
    ]
    assert records[1].prompt == "Justify its invariant."
    assert records[1].source_page == 2


def test_question_parser_accepts_three_digit_question_numbers_without_matching_a_year() -> None:
    """Support large objective sections while keeping four-digit metadata out of the archive."""
    records = parse_question_records("2026 Academic Year\nPART A\n100. Define an adjacency matrix. (1 mark)")
    assert [(record.question_number, record.prompt, record.marks) for record in records] == [
        ("100", "Define an adjacency matrix.", 1.0),
    ]


def test_positional_cie_parser_recovers_a_single_mark_only_in_the_marks_column() -> None:
    """Accept a numbered row's lone M cell and leave marks blank when only a BT cell is visible."""
    text = "\n".join([
        "[[PAGE 1]]", "CIE 1: Question Paper", "PART A",
        "1.1   Define a search tree.".ljust(90) + "2    1    1",
        "1.2".ljust(89) + "2",
        "      State the insertion rule.",
        "1.3   Explain a traversal.".ljust(95) + "1",
        "1.4   Explain a rotation.".ljust(90) + "2    2    3",
        "1.5   Name a tree invariant.".ljust(90) + "2    1    1",
    ])
    rows = parse_question_records(text, table_layout=True)
    assert [(row.question_number, row.marks) for row in rows] == [
        ("1.1", 2), ("1.2", 2), ("1.3", None), ("1.4", 2), ("1.5", 2),
    ]
    assert rows[1].prompt == "State the insertion rule."


def test_topic_similarity_rewards_complete_concept_matches() -> None:
    """Prefer a specific syllabus phrase over generic words in an exam prompt."""
    prompt = "Analyze the distance vector routing protocol and its convergence problem."
    assert topic_similarity(prompt, "Distance Vector Routing") > topic_similarity(prompt, "Routing")


def test_routing_table_addresses_stay_with_the_printed_question() -> None:
    """A dotted address at the start of a line is data inside the prompt."""
    text = """[[PAGE 1]]
CIE 2: Question Paper
PART A
1.1 Define a subnet. (2 marks)
PART B
1b Select the route using these entries:
192.0.2.0/25 interface 0
192.0.2.128/25 interface 1
198.51.100.1 is the destination. (5 marks)
2. Explain the default route. (3 marks)
"""
    for layout in (False, True):
        rows = parse_question_records(text, table_layout=layout)
        assert [(row.question_number, row.subpart) for row in rows] == [("1.1", None), ("1", "b"), ("2", None)]
        assert "192.0.2.0/25 interface 0 192.0.2.128/25 interface 1" in rows[1].prompt
        if not layout:
            assert rows[1].marks == 5


def test_scheme_title_and_numbered_scrutiny_sheet_stay_out_of_questions() -> None:
    """Preserve the two genuine papers around the scheme and the signed rubric."""
    text = """[[PAGE 1]]
IMPROVEMENT CIE : Question Paper
1. Describe the allocation scheme. (4 marks)
[[PAGE 2]]
IMPROVEMENT CIE : SCHEME
1. Award one point for the diagram.
[[PAGE 3]]
2. Award the remaining points for the explanation.
[[PAGE 4]]
CIE 2: Question Paper
1. Define a checksum. (2 marks)
[[PAGE 5]]
Course handling Faculties:
Name: Signature
1. First reviewer
2. Second reviewer
To be filled by the Scrutinizer:
Rubrics Points
1 Timely submission of the question paper 10
[[PAGE 6]]
CIE 3: Question Paper
1. Explain error detection. (5 marks)
"""
    rows = parse_question_records(text)
    assert [(row.source_page, row.marks) for row in rows] == [(1, 4), (4, 2), (6, 5)]


def test_split_open_book_scheme_title_excludes_the_following_answer_pages() -> None:
    """PDFs can emit each word of the assessment masthead on its own line."""
    text = """[[PAGE 1]]
CIE-II
:
Scheme
(Open
Book)
1. Award four points for the calculation.
[[PAGE 2]]
2. Award six points for the explanation.
[[PAGE 3]]
CIE 3: Question Paper
1. Describe an open book scheme. (5 marks)
"""
    rows = parse_question_records(text)
    assert [(row.source_page, row.marks) for row in rows] == [(3, 5)]


def test_hex_packet_bytes_do_not_supply_marks_or_start_inner_subparts() -> None:
    """The final byte of a packet dump is input to the question."""
    text = """[[PAGE 2]]
Semester End Examination
PART B
7 a Interpret the following packet from this network:
192.0.2.0/24
0 x 45 00 00 58 00 03 00 00 30 06 58 50 7C 4E 08 03 B4 0E 0F 09
a) Is the header complete?
b) Is the length consistent?
c) Give the destination address. (8 marks)
b Explain the header fields. (4 marks)
"""
    rows = parse_question_records(text)
    assert [(row.question_number, row.subpart, row.marks) for row in rows] == [("7", "a", 8), ("7", "b", 4)]
    assert "0E 0F 09 a) Is the header complete? b) Is the length consistent?" in rows[0].prompt


def test_cie_wrap_recovers_only_a_single_aligned_grading_triplet() -> None:
    """A wrapped prompt can carry its mark below its label between two printed rows."""
    lines = [
        "[[PAGE 3]]", "CIE 1: Question Paper", "PART B",
        "1a   Explain the model.".ljust(80) + "4    2    1",
        "1b   Decide whether the estimates are",
        "     dependent and justify the result.".ljust(80) + "6    3    2",
        "2    Describe the sampling method.".ljust(80) + "8    2    2",
        "3    Give the bounds that are",
        "     applicable to this model.".ljust(80) + "5    2    2",
        "     in the second experiment.".ljust(80) + "7    2    2",
        "4    Explain the observations.".ljust(80) + "4    2    2",
        "5    Interpret the following",
        "     measurements.".ljust(45) + "9    3    2",
        "6    Describe the measurements.".ljust(80) + "2    2    2",
        "7    State the intervals that are",
        "[[PAGE 4]]",
        "     supported by the data.".ljust(80) + "4    2    2",
        "8    Explain the alternative.".ljust(80) + "6    3    1",
        "9    Describe the conclusion.".ljust(80) + "8    3    2",
    ]
    rows = parse_question_records("\n".join(lines), table_layout=True)
    assert [(q.question_number, q.subpart, q.marks) for q in rows] == [
        ("1", "a", 4), ("1", "b", 6), ("2", None, 8), ("3", None, None),
        ("4", None, 4), ("5", None, None), ("6", None, 2), ("7", None, None),
        ("8", None, 6), ("9", None, 8),
    ]
    assert rows[1].prompt == "Decide whether the estimates are dependent and justify the result."


def test_worked_copy_under_repeated_question_masthead_requires_paired_paper_evidence() -> None:
    """Exclude a scored answer copy and its tail, retaining genuine papers with similar features."""
    header = "CIE-I : Question Paper\nCourse: Computing (CS123AB)\nDate: Apr 2025\nAnswer all questions"
    shared = "b. Identify the two output signals shown in the following trace:"
    questions = "1. What is the total delay? (2 marks)\nPART B\n2a Explain the diagram. (4 marks)\n" + shared
    closed = "[[PAGE 2]]\nCourse Outcomes\nCO1 Measure delay."
    key = (
        "1 Total delay=4+6=10 ms\n2 Total time=4*6=24 seconds\nPART B\n"
        "1. Diagram 2M, timing 3M\n2a Axes: 2M, explanation: 4M\n" + shared + "\nInput and clock"
    )
    tail = "[[PAGE 4]]\nCO2 Describe timing.\nL1 L2 CO1 CO2\nMarks 2 4 2 4"
    following = "[[PAGE 5]]\nCIE-II : Question Paper\n1. Define latency. (2 marks)"

    def replay(intervening: str, repeated_header: str, candidate: str, layout: bool) -> set[int | None]:
        """Return source pages emitted through the normal question-record parser."""
        text = "\n".join(("[[PAGE 1]]", header, questions, intervening, "[[PAGE 3]]",
                          repeated_header, candidate, tail, following))
        return {row.source_page for row in parse_question_records(text, table_layout=layout)}

    for layout in (False, True):
        assert replay(closed, header, key, layout) == {1, 5}
        # An open paper, a different sitting, or a different labelled prompt breaks the pairing.
        assert 3 in replay("[[PAGE 2]]\nContinue below.", header, key, layout)
        assert 3 in replay(closed, header.replace("Apr", "May"), key, layout)
        assert 3 in replay(closed, header, key.replace("output signals", "control signals"), layout)
        # A genuine repeated paper can include worked examples and component marks.
        assert 3 in replay(closed, header, key + "\n3. What happens if the clock doubles?", layout)
        assert 3 in replay(closed, header, key.replace("2M", "units"), layout)
        assert 3 in replay(closed, header, key.replace("=4*6=24", "is twenty-four"), layout)
        assert 3 in replay(closed, header, questions, layout)


def test_quiz_paper_restarts_after_scheme_and_skips_its_answered_copy() -> None:
    """An explicit test title can resume questions after either kind of answer segment."""
    header = "CIE - II: Test and Quiz Paper\nCourse & Code: Computing (CS123AB)\nDate: July 2024"
    prompts = [
        "1 Determine the signal period for the first recorded output.",
        "2 Calculate the delay between the two successive inputs.",
        "3 State the value stored in the indicated register.",
    ]
    paper = "\n".join([header, "PART A", *prompts])
    answered = "\n".join([header, "PART A", *(f"{q}\nAns: {n} ms" for n, q in enumerate(prompts, 1))])
    text = "\n".join(["[[PAGE 1]]", "CIE - I: Scheme", "1. Award points for the diagram.",
                      "[[PAGE 2]]", paper, "[[PAGE 3]]", "BT LEVELS L1 L2 L3 L4 L5 L6",
                      "[[PAGE 4]]", answered, "[[PAGE 5]]", "2. Explanation of the calculation.",
                      "[[PAGE 6]]", "Improvement Test and Quiz Paper", "PART A", prompts[0]])
    for layout in (False, True):
        rows = parse_question_records(text, table_layout=layout)
        assert [(q.source_page, q.question_number, q.assessment_type) for q in rows] == [
            (2, "1", "test"), (2, "2", "test"), (2, "3", "test"), (6, "1", "test"),
        ]
        for unpaired in (
            answered.replace("Ans: 1 ms", "Ans: ____").replace("Ans: 2 ms", "Ans: ____"),
            answered.replace("July 2024", "August 2024"),
            answered.replace("signal period", "signal amplitude"),
        ):
            other_paper = text.replace(answered, unpaired)
            assert any(q.source_page == 4 for q in parse_question_records(other_paper, table_layout=layout))
        # Answer sheets may replace the working instructions or the grading cells.
        key = answered.replace("first recorded output.", "first recorded output. Justify your result.")
        changed = text.replace(answered, key)
        assert [q.source_page for q in parse_question_records(changed, table_layout=layout)] == [2, 2, 2, 6]
        other = text.replace(answered, key.replace("CS123AB", "CS456AB"))
        assert any(q.source_page == 4 for q in parse_question_records(other, table_layout=layout))


def test_rvce_catalog_has_provenance_and_normalized_program_codes() -> None:
    """Check the RVCE catalog includes source authority and unique program identities."""
    catalog = load_rvce_catalog()
    assert catalog["institution"]["short_name"] == "RVCE"
    assert len(catalog["program_schemes"]) == 15
    assert any(program["code"] == "ET" and "TE" in program["aliases"] for program in catalog["program_schemes"])
