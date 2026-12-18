"""Measure question identity and printed mark extraction against an annotated local PDF."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

ROOT = Path(__file__).resolve().parents[1]
for source_root in (ROOT, ROOT / "backend"):
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))

from app.services.syllabus_service import (  # noqa: E402
    SyllabusTopic,
    extract_declared_course_codes,
    extract_syllabus_topics,
    select_syllabus_course_section,
)
from ml.concept_mapping.concept_identity import SourceConceptIdentity, source_concept_identity  # noqa: E402
from ml.concept_mapping.semantic_matcher import ConceptDocument, ConceptMatcher, MATCHER_VERSION  # noqa: E402
from ml.evaluation.offline_reranker import OfflineTopicReranker  # noqa: E402
from ml.preprocessing.exam_pdf import (  # noqa: E402
    QuestionPaperExtraction,
    extract_layout_text,
    mark_exam_page,
    select_question_paper_extraction,
)
from ml.preprocessing.pdf_extractor import extract_text  # noqa: E402
from ml.preprocessing.question_parser import ParsedQuestion, parse_question_records  # noqa: E402


type QuestionIdentity = tuple[int, str, str, str, str]
type AnnotatedMarks = dict[QuestionIdentity, float | None]


def load_annotation(path: Path, paper: Path) -> tuple[list[QuestionIdentity], AnnotatedMarks]:
    """Check the PDF checksum and load independently annotated identities and optional marks."""
    data = json.loads(path.read_text(encoding="utf-8"))
    with paper.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if not isinstance(data, dict) or data.get("paper_sha256") != digest:
        raise ValueError("Annotation paper_sha256 does not match this PDF")
    rows = data.get("questions")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Annotation requires a nonempty questions array")

    identities: list[QuestionIdentity] = []
    marks: AnnotatedMarks = {}
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Expected an object for question {index}")
        page = row.get("source_page")
        part = row.get("paper_part")
        number = row.get("question_number")
        subpart = row.get("subpart", "")
        assessment = row.get("assessment_type")
        if (
            type(page) is not int or page < 1
            or part not in ("A", "B", "C", "D")
            or not isinstance(number, str) or not number.strip()
            or not isinstance(subpart, str)
            or assessment not in ("test", "see")
        ):
            raise ValueError(f"Invalid page, Part, question label, or assessment for question {index}")
        identity = (page, part, number, subpart, assessment)
        identities.append(identity)
        if "marks" in row:
            value = row["marks"]
            if value is not None and (type(value) not in (int, float) or not 0 <= value <= 1000):
                raise ValueError(f"Invalid marks for question {index}")
            marks[identity] = value
    if any(count > 1 and identity in marks for identity, count in Counter(identities).items()):
        raise ValueError("An annotated mark requires a unique printed question identity")
    return identities, marks


def _identity(question: ParsedQuestion) -> QuestionIdentity:
    """Use the same page, Part, label, and assessment identity for each metric."""
    return (
        question.source_page or 0,
        question.paper_part or "",
        question.question_number or "",
        question.subpart or "",
        question.assessment_type or "",
    )


def score_identities(expected: list[QuestionIdentity], questions: list[ParsedQuestion]) -> dict[str, object]:
    """Compare parser output with printed identities and count duplicate predictions."""
    predicted = Counter(_identity(question) for question in questions)
    matched = Counter(expected) & predicted
    matched_count = matched.total()
    predicted_count = predicted.total()
    expected_by_page = Counter(row[0] for row in expected)
    predicted_by_page: Counter[int] = Counter()
    matched_by_page: Counter[int] = Counter()
    for row, count in predicted.items():
        predicted_by_page[row[0]] += count
    for row, count in matched.items():
        matched_by_page[row[0]] += count
    return {
        "expected": len(expected),
        "predicted": predicted_count,
        "matched": matched_count,
        "precision": matched_count / predicted_count if predicted_count else 0.0,
        "recall": matched_count / len(expected),
        "pages": [
            {
                "source_page": page,
                "expected": expected_by_page[page],
                "predicted": predicted_by_page[page],
                "matched": matched_by_page[page],
            }
            for page in sorted(expected_by_page.keys() | predicted_by_page.keys())
        ],
    }


def score_marks(
    expected: AnnotatedMarks, questions: list[ParsedQuestion],
    *, review_items: list[dict[str, object]] | None = None,
) -> dict[str, int]:
    """Score printed values only where the corresponding source row can be identified."""
    predictions: dict[QuestionIdentity, list[float | None]] = {}
    for question in questions:
        identity = _identity(question)
        if identity in expected:
            predictions.setdefault(identity, []).append(question.marks)

    counts = {
        "annotated_rows": len(expected),
        "expected_marks": sum(value is not None for value in expected.values()),
        "exact_marks": 0,
        "correct_blanks": 0,
        "wrong_marks": 0,
        "missing_marks": 0,
        "missing_rows": 0,
        "duplicate_rows": 0,
    }
    for identity, value in expected.items():
        candidates = predictions.get(identity, [])
        if not candidates:
            outcome = "missing_rows"
        elif len(candidates) > 1:
            outcome = "duplicate_rows"
        elif candidates[0] is None:
            outcome = "correct_blanks" if value is None else "missing_marks"
        else:
            outcome = "exact_marks" if candidates[0] == value else "wrong_marks"
        counts[outcome] += 1
        if review_items is not None and outcome not in {"exact_marks", "correct_blanks"}:
            page, part, number, subpart, assessment = identity
            review_items.append({
                "source_page": page,
                "paper_part": part,
                "question_number": number,
                "subpart": subpart,
                "assessment_type": assessment,
                "reason": outcome,
                "annotated_marks": value,
                "parsed_marks": candidates,
                "reviewer_decision": None,
            })
    return counts


def score_extraction(
    identities: list[QuestionIdentity], marks: AnnotatedMarks, questions: list[ParsedQuestion],
) -> dict[str, object]:
    """Include mark accuracy when the source annotation contains that evidence."""
    result = score_identities(identities, questions)
    if marks:
        result["marks"] = score_marks(marks, questions)
    return result


def score_topic_mapping(
    expected: dict[QuestionIdentity, SourceConceptIdentity | None],
    syllabus_topics: list[SyllabusTopic],
    parsed: list[ParsedQuestion],
    *, reranker: Callable[[str, list[ConceptDocument]], list[float]] | None = None,
) -> dict[str, object]:
    """Separate extraction, shortlist coverage, and final topic decisions."""
    corpus: list[ConceptDocument] = []
    source_ids: dict[SourceConceptIdentity, str] = {}
    ids_by_unit_name: dict[tuple[str, str], list[str]] = defaultdict(list)
    for topic in syllabus_topics:
        identity = source_concept_identity(topic.name, topic.unit_label, topic.parent_label)
        if identity not in source_ids:
            index = str(len(corpus))
            source_ids[identity] = index
            ids_by_unit_name[identity.unit, identity.name].append(index)
            corpus.append(ConceptDocument(index, topic.name, parent_name=topic.parent_label, unit_label=topic.unit_label))
    matcher = ConceptMatcher(corpus)
    question_rows: dict[QuestionIdentity, list[ParsedQuestion]] = defaultdict(list)
    for row in parsed:
        question_rows[_identity(row)].append(row)
    expected_mapped = sum(concept is not None for concept in expected.values())
    counts = {
        "missing_question": 0,
        "duplicate_question": 0,
        "missing_concept": 0,
        "ambiguous_concept": 0,
        "correct_mapping": 0,
        "incorrect_mapping": 0,
        "correct_abstention": 0,
        "missed_mapping": 0,
    }
    rows = []
    rankable_rows = 0
    top_five_hits = 0
    lexical_first_hits = 0
    reranked_first_hits = 0
    reranked_corpus_first_hits = 0
    reranked_corpus_top_five_hits = 0
    nonempty_shortlists = 0
    for identity, concept in expected.items():
        found = question_rows[identity]
        matching_ids = []
        if concept:
            if concept.parent:
                if concept in source_ids:
                    matching_ids = [source_ids[concept]]
            else:
                matching_ids = ids_by_unit_name[concept.unit, concept.name]
        decision = None
        expected_rank = None
        if not found:
            outcome = "missing_question"
        elif len(found) > 1:
            outcome = "duplicate_question"
        elif concept is not None and not matching_ids:
            outcome = "missing_concept"
        elif len(matching_ids) > 1:
            outcome = "ambiguous_concept"
        else:
            decision = matcher.match(found[0].prompt)
            if matching_ids:
                rankable_rows += 1
                expected_rank = next((
                    rank for rank, candidate in enumerate(decision.candidates[:5], start=1)
                    if candidate.concept_id == matching_ids[0]
                ), None)
                top_five_hits += int(expected_rank is not None)
                lexical_first_hits += int(expected_rank == 1)
                if reranker is not None:
                    scores = reranker(found[0].prompt, corpus)
                    if len(scores) != len(corpus):
                        raise ValueError("Reranker returned the wrong number of scores")
                    shortlist = [int(candidate.concept_id) for candidate in decision.candidates[:5]]
                    expected_index = int(matching_ids[0])
                    if shortlist:
                        nonempty_shortlists += 1
                        reranked_first_hits += int(max(shortlist, key=scores.__getitem__) == expected_index)
                    best_in_corpus = sorted(range(len(corpus)), key=scores.__getitem__, reverse=True)[:5]
                    reranked_corpus_first_hits += int(best_in_corpus[0] == expected_index)
                    reranked_corpus_top_five_hits += int(expected_index in best_in_corpus)
            if decision.concept_id is None:
                outcome = "correct_abstention" if concept is None else "missed_mapping"
            else:
                outcome = "correct_mapping" if decision.concept_id in matching_ids else "incorrect_mapping"
        counts[outcome] += 1
        rows.append({
            "identity": identity,
            "outcome": outcome,
            "matcher_status": decision.status if decision else None,
            "predicted_topic": decision.label if decision and decision.concept_id is not None else None,
            "expected_rank_at_5": expected_rank,
        })
    accepted = counts["correct_mapping"] + counts["incorrect_mapping"]
    report: dict[str, object] = {
        "model_version": MATCHER_VERSION,
        "candidate_count": len(corpus),
        "annotated_questions": len(expected),
        "expected_mapped": expected_mapped,
        "expected_abstentions": len(expected) - expected_mapped,
        "counts": counts,
        "evaluated_match_precision": counts["correct_mapping"] / accepted if accepted else None,
        "end_to_end_match_recall": counts["correct_mapping"] / expected_mapped if expected_mapped else None,
        "shortlist_at_5": {
            "eligible_rows": rankable_rows,
            "hits": top_five_hits,
            "eligible_recall": top_five_hits / rankable_rows if rankable_rows else None,
            "end_to_end_recall": top_five_hits / expected_mapped if expected_mapped else None,
        },
        "questions": rows,
    }
    if reranker is not None:
        report["reranker_experiment"] = {
            "eligible_rows": rankable_rows,
            "lexical_shortlists_with_candidates": nonempty_shortlists,
            "lexical_top_one_correct": lexical_first_hits,
            "reranked_shortlist_top_one_correct": reranked_first_hits,
            "reranked_corpus_top_one_correct": reranked_corpus_first_hits,
            "reranked_corpus_top_five_hits": reranked_corpus_top_five_hits,
        }
    return report


def evaluate_source_topics(
    annotation: Path, syllabus: Path, identities: list[QuestionIdentity], paper: QuestionPaperExtraction,
    *, reranker: Callable[[str, list[ConceptDocument]], list[float]] | None = None,
) -> dict[str, object]:
    """Bind topic annotations to a syllabus copy and use its course-scoped extraction as the candidate inventory."""
    data = json.loads(annotation.read_text(encoding="utf-8"))
    with syllabus.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if data.get("syllabus_sha256") != digest:
        raise ValueError("Annotation syllabus_sha256 does not match this file")
    code = data.get("course_code")
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Topic annotation requires a source course_code")
    code = code.strip().upper()
    declared = extract_declared_course_codes(paper.text)
    if declared and code not in declared:
        raise ValueError("The question paper declares a different course")
    section = select_syllabus_course_section(extract_text(syllabus), code)
    if not section:
        raise ValueError("The syllabus does not contain a source-bound section for this course")

    expected: dict[QuestionIdentity, SourceConceptIdentity | None] = {}
    identity_counts = Counter(identities)
    for index, (row, identity) in enumerate(zip(data["questions"], identities, strict=True), 1):
        if "expected_topic" not in row:
            continue
        if identity_counts[identity] > 1:
            raise ValueError(f"Duplicate topic annotation for question {index}")
        source = row["expected_topic"]
        if source is None:
            expected[identity] = None
            continue
        if not isinstance(source, dict) or any(
            not isinstance(source.get(field), str) or not source[field].strip()
            for field in ("name", "unit_label")
        ) or (source.get("parent_label") is not None and not isinstance(source["parent_label"], str)):
            raise ValueError(f"Invalid source topic identity for question {index}")
        expected[identity] = source_concept_identity(source["name"], source["unit_label"], source.get("parent_label"))
    if not expected:
        raise ValueError("Topic annotation requires at least one expected_topic")
    return {"course_code": code, **score_topic_mapping(expected, extract_syllabus_topics(section), paper.questions, reranker=reranker)}


def main() -> int:
    """Compare extraction and optionally evaluate source-linked topic suggestions."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paper", type=Path)
    parser.add_argument("annotation", type=Path)
    parser.add_argument("--syllabus", type=Path, help="Run a source-bound topic comparison using this syllabus PDF")
    parser.add_argument("--reranker-dir", type=Path, help="Compare a local ONNX cross-encoder and tokenizer with the lexical baseline")
    parser.add_argument("--mark-review-output", type=Path, help="Create a private JSON checklist of unresolved marks and source rows")
    args = parser.parse_args()
    if args.reranker_dir and not args.syllabus:
        parser.error("--reranker-dir requires --syllabus and topic annotations")

    try:
        expected, marks = load_annotation(args.annotation, args.paper)
        reader = PdfReader(args.paper)
        if max(row[0] for row in expected) > len(reader.pages):
            raise ValueError("Annotation references a page outside the PDF")
        pages = list(reader.pages)
        plain = "\n".join(mark_exam_page(index, page.extract_text() or "") for index, page in enumerate(pages, 1))
        layout = extract_layout_text(pages, max_chars=500_000)
        selected = select_question_paper_extraction(pages, plain, max_chars=500_000, part_a_is_quiz=True, pdf_data=args.paper.read_bytes())
        results = {
            "plain": score_extraction(expected, marks, parse_question_records(plain, part_a_is_quiz=True)),
            "layout": score_extraction(expected, marks, parse_question_records(layout, part_a_is_quiz=True, table_layout=True)),
            "selected": {"mode": selected.mode, **score_extraction(expected, marks, selected.questions)},
        }
        if args.syllabus:
            reranker = OfflineTopicReranker(args.reranker_dir) if args.reranker_dir else None
            mapping = evaluate_source_topics(args.annotation, args.syllabus, expected, selected, reranker=reranker)
            if reranker:
                mapping["reranker_artifacts"] = {"model_sha256": reranker.model_sha256, "tokenizer_sha256": reranker.tokenizer_sha256}
            results["topic_mapping"] = mapping
        if args.mark_review_output:
            if not marks:
                raise ValueError("--mark-review-output requires printed mark annotations")
            review_items: list[dict[str, object]] = []
            score_marks(marks, selected.questions, review_items=review_items)
            with args.paper.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            review = {"paper_sha256": checksum, "extraction_mode": selected.mode, "rows": review_items}
            with args.mark_review_output.open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(review, indent=2) + "\n")
    except (OSError, ValueError, PdfReadError) as exc:
        parser.exit(2, f"Exam layout evaluation failed: {exc}\n")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
