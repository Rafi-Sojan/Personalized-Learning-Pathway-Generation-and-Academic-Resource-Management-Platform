"""Synthetic regressions for displaced RVCE table cells and obscured labels."""

from ml.preprocessing.question_parser import ParsedQuestion, parse_question_records


def _parse(lines: list[str]) -> list[ParsedQuestion]:
    """Parse a marked page using the same table mode as the PDF layout fallback."""
    text = "\n".join(["[[PAGE 7]]", "CIE 2: Question Paper", "PART B", *lines])
    return parse_question_records(text, table_layout=True)


def test_shifted_rows_require_scored_prompts_and_ordered_labels() -> None:
    """Recover explicit M cells and identify both missing labels as inferred."""
    lines = [
        " " * 90 + "9     2     3",
        "        Determine the output voltage.",
        " " * 90 + "7     3     2",
        "2       Explain the circuit.",
        " " * 90 + "4     2",
        "3a      Calculate the load.",
        " " * 90 + "6     3     1",
        "3b      Compare both voltages.",
        "        Use the readings to find the power.".ljust(90) + "8           2",
        "5a      Describe the apparatus.".ljust(90) + "3     1     1",
        "5b      Record the observations.",
    ]
    rows = _parse(lines)
    assert [(q.question_number, q.subpart, q.marks) for q in rows] == [
        ("1", None, 9), ("2", None, 7), ("3", "a", 4), ("3", "b", 6),
        ("4", None, 8), ("5", "a", 3), ("5", "b", None),
    ]
    assert [q.question_number for q in rows if q.source_label_inferred] == ["1", "4"]
    assert all(q.source_extraction_partial == q.source_label_inferred for q in rows)
    assert all(q.source_page == 7 and q.assessment_type == "test" for q in rows)
    assert rows[3].prompt == "Compare both voltages."
    assert rows[4].prompt == "Use the readings to find the power."
    for replacement in ["", " " * 96 + "3     2", "        Use only the given values."]:
        assert "4" not in [q.question_number for q in _parse(lines[:8] + [replacement] + lines[9:])]
    assert not any(q.source_label_inferred for q in _parse(lines[:8] + ["OR"] + lines[8:]))
    assert not any(q.source_label_inferred for q in _parse(lines[:8] + ["4. Other prompt"] + lines[8:]))


def test_trailing_grades_are_not_shifted_onto_the_next_label() -> None:
    """A repeated detached triplet below each label does not establish a leading shift."""
    lines = [
        "1      Show the initial state.", " " * 90 + "4     2     1",
        "2      Explain the transition.", " " * 90 + "5     3     1",
        "3      Define the final state.", " " * 90 + "6     3     2",
    ]
    assert [q.marks for q in _parse(lines)] == [None, None, None]


def test_stretched_triplets_require_repeated_spacing_and_unique_grade() -> None:
    """Shifted columns can retain relative spacing even on multiline prompts."""
    lines = [
        "Questions".ljust(130) + "M    BT    CO",
        "1      Name an algorithm.".ljust(90) + "3     2     2",
        "2      Define its input.".ljust(90) + "4     2     1",
        "3      Specify its output.".ljust(90) + "5     3     1",
        "4      Draw a diagram.".ljust(125) + "7     2     2",
        "5      Explain the algorithm.",
        "       Include a trace.".ljust(130) + "8     2     3",
        "6      Compare the results.".ljust(135) + "6     3     3",
        "7      Justify your choice.".ljust(135) + "9     3     1",
        "       Discuss alternatives.".ljust(130) + "5     3     2",
    ]
    rows = _parse(lines)
    assert [q.marks for q in rows] == [3, 4, 5, 7, 8, 6, None]
    assert rows[4].prompt.endswith("Include a trace.")
    assert [q.marks for q in _parse(lines[1:])][3:] == [None] * 4


def test_closed_table_can_separate_last_scored_paragraph_from_previous_outcome() -> None:
    """Require a separate outcome cell and the footer before extending the sequence."""
    lines = [
        "2      Find the current.".ljust(90) + "6     2     2",
        "3      Define gain.".ljust(90) + "4     2     3",
        "4(a)   Calculate resistance.".ljust(90) + "3     2     1",
        "4(b)   Explain the result.".ljust(102) + "2",
        "       In a second experiment the voltages are recorded".ljust(90) + "7     2     4",
        "       at regular intervals. Calculate the mean.",
        "ALL THE BEST",
    ]
    rows = _parse(lines)
    assert rows[-2].marks is None and rows[-2].prompt == "Explain the result."
    assert rows[-1].source_label_inferred and rows[-1].question_number == "5"
    assert rows[-1].marks == 7 and rows[-1].prompt.startswith("In a second")
    assert not any(q.source_label_inferred for q in _parse(lines[:-1]))
    lines[3] = "4(b)   Explain the result."
    assert not any(q.source_label_inferred for q in _parse(lines))


def test_see_split_cells_preserve_formula_and_reject_unaligned_digits() -> None:
    """Only a separated and aligned grading suffix may precede a formula fragment."""
    text = "\n".join([
        "[[PAGE 2]]", "Semester End Examination", "PART B",
        "1a     Explain the graph.".ljust(90) + "04     2        2",
        "1b     Evaluate the integral.",
        "       of the function".ljust(90) + "06     3        2 dx",
        "2a     Write the expression.".ljust(90) + "05     2        1",
        "2b     Calculate the result.",
        "       using the values".ljust(60) + "08     3        2 dx",
        "3a     Plot the curve.".ljust(90) + "04     2        2",
    ])
    rows = parse_question_records(text, table_layout=True)
    assert [row.marks for row in rows] == [4, 6, 5, None, 4]
    assert rows[1].prompt.endswith("function dx")
