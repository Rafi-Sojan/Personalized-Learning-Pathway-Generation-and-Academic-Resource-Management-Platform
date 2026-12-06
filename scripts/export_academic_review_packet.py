"""Export source-linked syllabus, question, and roadmap CSVs for academic review.

The exporter makes authenticated ``GET`` requests only. It never reviews,
approves, maps, or changes course data. Set ``ILR_REVIEW_API_TOKEN`` in the
environment instead of passing a bearer token on the command line.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


SYLLABUS_COLUMNS = (
    "record_id",
    "syllabus_version_id",
    "source_resource_id",
    "source_filename",
    "source_page",
    "record_type",
    "unit_label",
    "parent_label",
    "hours",
    "source_text",
    "normalized_text",
    "extraction_confidence",
    "current_review_status",
    "mapped_concept_id",
    "reviewer_decision",
    "reviewer_name",
    "reviewed_on",
    "reviewer_notes",
)
CONCEPT_COLUMNS = (
    "concept_id",
    "course_id",
    "name",
    "unit_label",
    "unit_sequence",
    "source_page",
    "syllabus_version_id",
    "parent_concept_id",
    "estimated_minutes",
    "current_review_status",
    "accepted_prerequisite_ids",
    "suggested_prerequisite_ids",
    "reviewer_decision",
    "reviewer_name",
    "reviewed_on",
    "reviewer_notes",
)
QUESTION_COLUMNS = (
    "question_id",
    "course_id",
    "exam_year",
    "source",
    "source_document",
    "source_resource_id",
    "source_page",
    "assessment_type",
    "paper_part",
    "question_kind",
    "question_number",
    "subpart",
    "question_format",
    "marks",
    "prompt",
    "suggested_concept_id",
    "suggested_topic_label",
    "mapping_confidence",
    "mapping_metadata",
    "current_review_status",
    "reviewer_decision",
    "reviewer_concept_id",
    "reviewer_name",
    "reviewed_on",
    "reviewer_notes",
)
ROADMAP_COLUMNS = (
    "plan_id",
    "scope_type",
    "mode",
    "start_date",
    "target_date",
    "daily_minutes",
    "revision_minutes",
    "course_id",
    "course_code",
    "course_title",
    "concept_id",
    "concept_name",
    "scheduled_date",
    "minutes",
    "activity_type",
    "modality",
    "unit_label",
    "source_page",
    "assessment_scope",
    "syllabus_version_id",
    "evidence_question_ids",
    "current_status",
    "algorithm_rationale",
    "reviewer_decision",
    "reviewer_name",
    "reviewed_on",
    "reviewer_notes",
)


def parse_arguments() -> argparse.Namespace:
    """Read the target API, owned course, and ignored output directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--course-id", required=True, help="owned course identifier to export")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="API origin without a trailing API path")
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="new empty private local review output directory",
    )
    return parser.parse_args()


def fetch_json(url: str, headers: Mapping[str, str]) -> object:
    """Fetch one JSON response with bounded diagnostics and no secret echoing."""
    request = Request(url, headers={"Accept": "application/json", **headers}, method="GET")
    try:
        with urlopen(request, timeout=20) as response:  # noqa: S310 - URL is an explicit operator input.
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise SystemExit(f"Review export request failed with HTTP {exc.code} for {exc.url}") from exc
    except (URLError, TimeoutError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Review export request failed: {exc}") from exc


def require_list(payload: object, label: str) -> list[dict[str, Any]]:
    """Validate a list-of-object API contract before writing any reviewer worksheet."""
    if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
        raise SystemExit(f"Expected a list of objects from {label}; no review packet was written")
    return [dict(item) for item in payload]


def require_object_or_none(payload: object, label: str) -> dict[str, Any] | None:
    """Validate an optional active-roadmap response before serializing it."""
    if payload is None:
        return None
    if not isinstance(payload, dict):
        raise SystemExit(f"Expected an object or null from {label}; no review packet was written")
    return dict(payload)


def write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Mapping[str, object]]) -> None:
    """Write one new CSV and remove only a failed partial file created by this invocation."""
    try:
        with path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    except FileExistsError:
        # A collision may hold reviewer decisions and must remain untouched.
        raise
    except Exception:
        # Exclusive creation means this invocation owns the partial output.
        path.unlink(missing_ok=True)
        raise


def json_cell(value: object) -> str:
    """Serialize list and object evidence into a stable single CSV cell."""
    return json.dumps(value if value is not None else [], ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def blank_decision_fields() -> dict[str, str]:
    """Return empty reviewer-owned fields without implying an academic decision."""
    return {
        "reviewer_decision": "",
        "reviewer_name": "",
        "reviewed_on": "",
        "reviewer_notes": "",
    }


def prepare_new_outputs(output_dir: Path, filenames: Sequence[str]) -> dict[str, Path]:
    """Create an empty packet directory while refusing to mix a new packet with existing evidence."""
    if output_dir.exists() and not output_dir.is_dir():
        raise SystemExit(f"Review packet output must be a directory: {output_dir}")
    if output_dir.is_dir() and any(output_dir.iterdir()):
        raise FileExistsError(
            "Refusing to overwrite or mix review-packet evidence in a directory that is not empty; choose a new directory or archive the existing evidence: "
            + str(output_dir)
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    outputs = {filename: output_dir / filename for filename in filenames}
    existing = [str(path) for path in outputs.values() if path.exists()]
    if existing:
        raise FileExistsError(
            "Refusing to overwrite existing review-packet output; choose a new directory or archive the completed packet: "
            + ", ".join(existing)
        )
    return outputs


def write_manifest(path: Path, manifest: Mapping[str, object]) -> None:
    """Create a new evidence-only packet manifest without replacing a prior export record."""
    try:
        with path.open("x", encoding="utf-8") as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2, sort_keys=True)
            stream.write("\n")
    except FileExistsError:
        # The manifest is part of a completed evidence packet and cannot be replaced.
        raise
    except Exception:
        # Exclusive creation means this invocation owns the partial output.
        path.unlink(missing_ok=True)
        raise


def syllabus_rows(records: Sequence[Mapping[str, Any]], source_names: Mapping[str, str]) -> list[dict[str, object]]:
    """Transform API syllabus records into page-linked review rows."""
    rows: list[dict[str, object]] = []
    for record in records:
        resource_id = str(record.get("source_resource_id") or "")
        rows.append(
            {
                "record_id": record.get("id", ""),
                "syllabus_version_id": record.get("syllabus_version_id", ""),
                "source_resource_id": resource_id,
                "source_filename": source_names.get(resource_id, ""),
                "source_page": record.get("source_page", ""),
                "record_type": record.get("record_type", ""),
                "unit_label": record.get("unit_label", ""),
                "parent_label": record.get("parent_label", ""),
                "hours": record.get("hours", ""),
                "source_text": record.get("source_text", ""),
                "normalized_text": record.get("normalized_text", ""),
                "extraction_confidence": record.get("confidence", ""),
                "current_review_status": record.get("review_status", ""),
                "mapped_concept_id": record.get("mapped_concept_id", ""),
                **blank_decision_fields(),
            }
        )
    return rows


def concept_rows(concepts: Sequence[Mapping[str, Any]]) -> list[dict[str, object]]:
    """Transform owned syllabus concepts into hierarchy and workload review rows."""
    rows: list[dict[str, object]] = []
    for concept in concepts:
        rows.append(
            {
                "concept_id": concept.get("id", ""),
                "course_id": concept.get("course_id", ""),
                "name": concept.get("name", ""),
                "unit_label": concept.get("unit_label", ""),
                "unit_sequence": concept.get("unit_sequence", ""),
                "source_page": concept.get("source_page", ""),
                "syllabus_version_id": concept.get("syllabus_version_id", ""),
                "parent_concept_id": concept.get("parent_concept_id", ""),
                "estimated_minutes": concept.get("estimated_minutes", ""),
                "current_review_status": concept.get("review_status", ""),
                "accepted_prerequisite_ids": json_cell(concept.get("prerequisites")),
                "suggested_prerequisite_ids": json_cell(concept.get("suggested_prerequisites")),
                **blank_decision_fields(),
            }
        )
    return rows


def question_rows(questions: Sequence[Mapping[str, Any]]) -> list[dict[str, object]]:
    """Transform parsed questions into Part/type/mapping review rows with source coordinates."""
    rows: list[dict[str, object]] = []
    for question in questions:
        rows.append(
            {
                "question_id": question.get("id", ""),
                "course_id": question.get("course_id", ""),
                "exam_year": question.get("exam_year", ""),
                "source": question.get("source", ""),
                "source_document": question.get("source_document", ""),
                "source_resource_id": question.get("source_resource_id", ""),
                "source_page": question.get("source_page", ""),
                "assessment_type": question.get("assessment_type", ""),
                "paper_part": question.get("paper_part", ""),
                "question_kind": question.get("question_kind", ""),
                "question_number": question.get("question_number", ""),
                "subpart": question.get("subpart", ""),
                "question_format": question.get("question_format", ""),
                "marks": question.get("marks", ""),
                "prompt": question.get("prompt", ""),
                "suggested_concept_id": question.get("concept_id", ""),
                "suggested_topic_label": question.get("topic_label", ""),
                "mapping_confidence": question.get("mapping_confidence", ""),
                "mapping_metadata": json_cell(question.get("mapping_metadata")),
                "current_review_status": question.get("review_status", ""),
                "reviewer_concept_id": "",
                **blank_decision_fields(),
            }
        )
    return rows


def roadmap_rows(plan: Mapping[str, Any] | None) -> list[dict[str, object]]:
    """Transform the optional active plan into source/evidence-linked scheduling review rows."""
    if plan is None:
        return []
    plan_fields = {
        "plan_id": plan.get("id", ""),
        "scope_type": plan.get("scope_type", ""),
        "mode": plan.get("mode", ""),
        "start_date": plan.get("start_date", ""),
        "target_date": plan.get("target_date", ""),
        "daily_minutes": plan.get("daily_minutes", ""),
        "revision_minutes": plan.get("revision_minutes", ""),
    }
    rows: list[dict[str, object]] = []
    for item in plan.get("items", []):
        if not isinstance(item, dict):
            continue
        rows.append(
            {
                **plan_fields,
                "course_id": item.get("course_id", ""),
                "course_code": item.get("course_code", ""),
                "course_title": item.get("course_title", ""),
                "concept_id": item.get("concept_id", ""),
                "concept_name": item.get("concept_name", ""),
                "scheduled_date": item.get("scheduled_date", ""),
                "minutes": item.get("minutes", ""),
                "activity_type": item.get("activity_type", ""),
                "modality": item.get("modality", ""),
                "unit_label": item.get("unit_label", ""),
                "source_page": item.get("source_page", ""),
                "assessment_scope": item.get("assessment_scope", ""),
                "syllabus_version_id": item.get("syllabus_version_id", ""),
                "evidence_question_ids": json_cell(item.get("evidence_question_ids")),
                "current_status": item.get("status", ""),
                "algorithm_rationale": item.get("reason", ""),
                **blank_decision_fields(),
            }
        )
    return rows


def export_review_packet(
    output_dir: Path,
    course_id: str,
    sources: Sequence[Mapping[str, Any]],
    records: Sequence[Mapping[str, Any]],
    concepts: Sequence[Mapping[str, Any]],
    questions: Sequence[Mapping[str, Any]],
    plan: Mapping[str, Any] | None,
) -> dict[str, int]:
    """Write blank-decision academic worksheets and an evidence-only packet manifest."""
    source_names = {str(source.get("id")): str(source.get("title", "")) for source in sources}
    worksheets = {
        "syllabus-record-review.csv": (SYLLABUS_COLUMNS, syllabus_rows(records, source_names)),
        "concept-review.csv": (CONCEPT_COLUMNS, concept_rows(concepts)),
        "question-review.csv": (QUESTION_COLUMNS, question_rows(questions)),
        "roadmap-review.csv": (ROADMAP_COLUMNS, roadmap_rows(plan)),
    }
    outputs = prepare_new_outputs(output_dir, (*worksheets, "review-packet-manifest.json"))
    created: list[Path] = []
    try:
        for filename, (fieldnames, rows) in worksheets.items():
            write_csv(outputs[filename], fieldnames, rows)
            created.append(outputs[filename])
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    manifest = {
        "course_id": course_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "packet_purpose": "Academic review only; no exported field is an approval decision.",
        "worksheets": {filename: len(rows) for filename, (_, rows) in worksheets.items()},
    }
    try:
        write_manifest(outputs["review-packet-manifest.json"], manifest)
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return {filename: len(rows) for filename, (_, rows) in worksheets.items()}


def api_url(base_url: str, path: str, query: Mapping[str, str]) -> str:
    """Build a stable API URL without allowing duplicate or unencoded query parameters."""
    return f"{base_url.rstrip('/')}{path}?{urlencode(query)}"


def main() -> int:
    """Fetch owned API evidence and create a private academic-review packet."""
    arguments = parse_arguments()
    token = os.getenv("ILR_REVIEW_API_TOKEN")
    if not token:
        raise SystemExit("Set ILR_REVIEW_API_TOKEN in the environment before exporting a review packet")
    headers = {"Authorization": f"Bearer {token}"}
    course_query = {"course_id": arguments.course_id}
    sources = require_list(
        fetch_json(api_url(arguments.base_url, "/api/v1/syllabus/sources", course_query), headers),
        "syllabus sources",
    )
    records = require_list(
        fetch_json(api_url(arguments.base_url, "/api/v1/syllabus/records", course_query), headers),
        "syllabus records",
    )
    concepts = require_list(
        fetch_json(api_url(arguments.base_url, "/api/v1/concepts", {**course_query, "syllabus_only": "true"}), headers),
        "concepts",
    )
    questions = require_list(
        fetch_json(api_url(arguments.base_url, "/api/v1/exams/questions", course_query), headers),
        "questions",
    )
    plan = require_object_or_none(
        fetch_json(api_url(arguments.base_url, "/api/v1/roadmap/active", course_query), headers),
        "active roadmap",
    )
    counts = export_review_packet(
        arguments.output_dir,
        arguments.course_id,
        sources,
        records,
        concepts,
        questions,
        plan,
    )
    print(f"Created academic review packet at {arguments.output_dir}")
    for filename, count in counts.items():
        print(f"- {filename}: {count} rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
