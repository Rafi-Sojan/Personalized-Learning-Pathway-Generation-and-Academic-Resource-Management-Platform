"""Synthetic RVCE-style retrieval cases with no copied question text."""

import pytest

from ml.concept_mapping.semantic_matcher import ConceptDocument, ConceptMatcher, MatcherConfig
from ml.evaluation.concept_matching import evaluate_concept_matching


TOPICS = (
    ConceptDocument("rank", "Rank of matrices - Rank of a matrix by echelon form", unit_label="I"),
    ConceptDocument("eigen", "Eigenvalues and eigenvectors - properties", unit_label="I"),
    ConceptDocument("power", "Largest eigenvalue by power method", unit_label="I"),
    ConceptDocument("system", "Consistency of system of linear equations", unit_label="I"),
    ConceptDocument("series", "Taylor’s and Maclaurin’s series for a function of a single variable", unit_label="II"),
    ConceptDocument("jac", "Jacobians - properties and problems", unit_label="III"),
    ConceptDocument("extrema", "Extreme values - method of Lagrange multipliers", unit_label="III"),
    ConceptDocument("double", "Double integrals - introduction", unit_label="IV"),
    ConceptDocument("triple", "Triple integrals - introduction", unit_label="IV"),
    ConceptDocument("fit", "Curve fitting by method of least squares", unit_label="V"),
    ConceptDocument("stats", "Correlation coefficient and linear regression analysis", unit_label="V"),
)


@pytest.mark.parametrize(("prompt", "expected"), [
    ("Determine the rank of the matrix after interchanging two rows.", "rank"),
    ("Calculate the rank ofa matrix with dependent columns.", "rank"),
    ("Given an eigenvector, compute its corresponding eigenvalue.", "eigen"),
    ("Check consistency and solve the system of equations.", "system"),
    ("Obtain Taylor's series about the origin.", "series"),
    ("Calculate the Jacobian for this transformation.", "jac"),
    ("Optimize the cost using Lagrange’s multiplier method.", "extrema"),
    ("Evaluate the integral of f dz dx dy.", "triple"),
    ("Fit a polynomial by the method ofleast squares.", "fit"),
    ("Obtain both lines of regression for these observations.", "stats"),
])
def test_retrieves_printed_topic(prompt: str, expected: str) -> None:
    """Require a reviewable source label and bounded evidence for every suggestion."""
    result = ConceptMatcher(TOPICS).match(prompt)
    assert result.concept_id == expected
    assert result.candidates[0].evidence
    assert prompt not in str(result.as_metadata())


@pytest.mark.parametrize("prompt", [
    "Find the determinant from the eigenvalues.",
    "Obtain the rank of the student in the class.",
    "Estimate the next observation from the data.",
    "A system has several equations. Find the solution.",
    "Use Taylor's theorem to estimate the remainder.",
    "Evaluate dx dy dx.",
    "Evaluate dx dy dz dt.",
    "Describe logistic regression.",
    "Draw the logistic regression line.",
    "Determine the non-linear regression line.",
    "Examine consistency of this nonlinear system of equations.",
    "Unit III. Show that x = 2.",
    "Compare the Jacobian and Taylor series.",
    "Find the rank of the matrix and the lines of regression.",
])
def test_does_not_force_assignment(prompt: str) -> None:
    """Keep incomplete, unrelated and multi-topic evidence out of automatic mappings."""
    decision = ConceptMatcher(TOPICS, MatcherConfig(top_k=1)).match(prompt)
    assert decision.concept_id is None
    assert decision.label == "Unmapped"


def test_repeated_labels_require_explicit_unit_context() -> None:
    """Resolve printed units without treating question numbers or variables as units."""
    matcher = ConceptMatcher([
        ConceptDocument("a", "Normalization", unit_label="Unit I"),
        ConceptDocument("b", "Normalization", unit_label="IV"),
    ], MatcherConfig(top_k=1))
    for prompt in ("Unit 1: explain normalization.", "UNIT-I: Explain normalization."):
        result = matcher.match(prompt)
        assert result.concept_id == "a"
        assert "explicit unit" in result.candidates[0].evidence
    assert matcher.match("Unit IV: explain normalization.").concept_id == "b"
    for prompt in ("(iv) Explain normalization.", "Unit I and Unit IV normalization.", "Unit V normalization."):
        assert matcher.match(prompt).concept_id is None
    assert ConceptMatcher(TOPICS).match("Unit V: find the rank of the matrix.").concept_id is None


def test_cues_are_bounded_and_require_a_source() -> None:
    """Neither out-of-window notation nor an absent syllabus entry can supply a label."""
    prompt = "Evaluate the integral dx dy dz."
    assert ConceptMatcher(TOPICS, MatcherConfig(max_prompt_tokens=5)).match(prompt).concept_id is None
    assert ConceptMatcher([TOPICS[7]]).match(prompt).concept_id is None
    assert ConceptMatcher([]).match(prompt).status == "no_candidates"
    assert ConceptMatcher(TOPICS).match("???").status == "no_evidence"


def test_short_acronym_and_mixed_topics() -> None:
    """Ignore derived stop words and keep distinct acronym and exact hits under review."""
    matcher = ConceptMatcher([
        ConceptDocument("if", "Interpolation formulas"),
        ConceptDocument("cnn", "Convolutional neural networks"),
        ConceptDocument("rnn", "Recurrent neural networks"),
    ])
    assert matcher.match("If the sum is zero, prove the identity.").concept_id is None
    assert matcher.match("Compare CNN and recurrent neural networks.").status == "ambiguous"


def test_shortlist_metric_includes_misses_but_excludes_expected_abstention() -> None:
    """Measure retrieval separately from acceptance when two units share the same label."""
    concepts = [{"id": key, "name": "Normalization", "unit_label": key} for key in ("I", "II")]
    report = evaluate_concept_matching([
        {"concepts": concepts, "prompt": "Define normalization.", "expected": "II"},
        {"concepts": concepts, "prompt": "xyz", "expected": "I"},
        {"concepts": concepts, "prompt": "Define normalization.", "expected": None},
    ])
    assert report["matcher_recall_at_5"] == 0.5
    assert report["matcher_recall"] == 0.0
    assert report["matcher_abstention_accuracy"] == 1.0
