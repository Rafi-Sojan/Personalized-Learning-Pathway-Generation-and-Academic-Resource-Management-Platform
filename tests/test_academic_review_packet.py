"""Regression coverage for source-linked academic review packet exports."""

import csv
import json

import pytest

from scripts.export_academic_review_packet import export_review_packet


def test_export_review_packet_preserves_provenance_and_blank_decisions(tmp_path) -> None:
    """Create each worksheet with source evidence and no pre-filled academic decision."""
    counts = export_review_packet(
        tmp_path,
        "course-1",
        [{"id": "source-1", "title": "syllabus.pdf"}],
        [
            {
                "id": "record-1",
                "syllabus_version_id": "version-1",
                "source_resource_id": "source-1",
                "source_page": 3,
                "record_type": "topic",
                "source_text": "Linear algebra",
                "confidence": 0.88,
                "review_status": "pending_review",
            }
        ],
        [{"id": "concept-1", "course_id": "course-1", "name": "Matrices", "source_page": 3}],
        [
            {
                "id": "question-1",
                "course_id": "course-1",
                "exam_year": 2025,
                "source_document": "cie.pdf",
                "source_page": 2,
                "prompt": "Find the rank.",
                "mapping_metadata": {"status": "abstained"},
            }
        ],
        {
            "id": "plan-1",
            "scope_type": "course",
            "mode": "cie",
            "items": [
                {
                    "course_id": "course-1",
                    "concept_id": "concept-1",
                    "concept_name": "Matrices",
                    "source_page": 3,
                }
            ],
        },
    )
    assert counts == {
        "syllabus-record-review.csv": 1,
        "concept-review.csv": 1,
        "question-review.csv": 1,
        "roadmap-review.csv": 1,
    }
    with (tmp_path / "syllabus-record-review.csv").open(encoding="utf-8", newline="") as stream:
        syllabus_row = next(csv.DictReader(stream))
    assert syllabus_row["source_filename"] == "syllabus.pdf"
    assert syllabus_row["reviewer_decision"] == ""
    with (tmp_path / "question-review.csv").open(encoding="utf-8", newline="") as stream:
        question_row = next(csv.DictReader(stream))
    assert json.loads(question_row["mapping_metadata"]) == {"status": "abstained"}
    assert question_row["reviewer_concept_id"] == ""
    manifest = json.loads((tmp_path / "review-packet-manifest.json").read_text(encoding="utf-8"))
    assert manifest["course_id"] == "course-1"
    original = (tmp_path / "question-review.csv").read_text(encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        export_review_packet(
            tmp_path,
            "course-1",
            [{"id": "source-1", "title": "syllabus.pdf"}],
            [],
            [],
            [],
            None,
        )
    assert (tmp_path / "question-review.csv").read_text(encoding="utf-8") == original


def test_export_review_packet_requires_an_empty_output_directory(tmp_path) -> None:
    """Refuse a new course-evidence packet when even unrelated prior material occupies the target directory."""
    output_dir = tmp_path / "mixed-evidence"
    output_dir.mkdir()
    (output_dir / "reviewer-notes.txt").write_text("retain", encoding="utf-8")

    with pytest.raises(FileExistsError, match="directory that is not empty"):
        export_review_packet(output_dir, "course-1", [], [], [], [], None)

    assert (output_dir / "reviewer-notes.txt").read_text(encoding="utf-8") == "retain"
    assert not (output_dir / "review-packet-manifest.json").exists()
