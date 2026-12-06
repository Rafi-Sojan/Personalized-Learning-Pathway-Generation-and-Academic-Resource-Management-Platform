"""Regression coverage for source-linked RVCE academic review packet generation."""

import csv
import json

import pytest

from scripts.export_rvce_review_packet import ROOT, export_review_packet


def test_review_packet_preserves_provenance_and_never_prefills_decisions(tmp_path) -> None:
    """Create deterministic worksheets that retain evidence but defer every academic judgment."""
    source_candidates = json.loads((ROOT / "database" / "rvce_course_candidates.json").read_text(encoding="utf-8"))
    candidates = [source_candidates[0]]
    conflicts = [
        {
            **candidates[0],
            "program_code": candidates[0]["program_code"],
            "scheme_year": candidates[0]["scheme_year"],
            "semester": candidates[0]["semester"],
            "course_code": candidates[0]["course_code"],
            "title": "Candidate A",
            "source_page": 65,
        },
        {
            **candidates[0],
            "program_code": "CV",
            "scheme_year": 2025,
            "semester": 4,
            "course_code": "CV247TAE",
            "title": "Candidate B",
            "source_page": 67,
        },
    ]
    candidates_path = tmp_path / "candidates.json"
    conflicts_path = tmp_path / "conflicts.json"
    candidates_path.write_text(json.dumps(candidates), encoding="utf-8")
    conflicts_path.write_text(json.dumps(conflicts), encoding="utf-8")
    candidates_output, conflicts_output = export_review_packet(candidates_path, conflicts_path, tmp_path / "review")
    with candidates_output.open(encoding="utf-8", newline="") as handle:
        candidate_rows = list(csv.DictReader(handle))
    with conflicts_output.open(encoding="utf-8", newline="") as handle:
        conflict_rows = list(csv.DictReader(handle))
    assert candidate_rows == [
        {
            "candidate_key": ":".join(str(candidates[0][field]).upper() if field in {"program_code", "course_code"} else str(candidates[0][field]) for field in ("program_code", "scheme_year", "semester", "course_code")),
            "program_code": str(candidates[0]["program_code"]),
            "scheme_year": str(candidates[0]["scheme_year"]),
            "semester": str(candidates[0]["semester"]),
            "course_code": str(candidates[0]["course_code"]),
            "title": str(candidates[0]["title"]),
            "credits": str(candidates[0]["credits"]),
            "category": str(candidates[0].get("category") or ""),
            "contact_hours": str(candidates[0].get("contact_hours") or ""),
            "prerequisites": json.dumps(candidates[0].get("prerequisites", []), ensure_ascii=False, sort_keys=True),
            "outcomes": json.dumps(candidates[0].get("outcomes", []), ensure_ascii=False, sort_keys=True),
            "source_filename": str(candidates[0]["source_filename"]),
            "source_page": str(candidates[0]["source_page"]),
            "source_checksum": str(candidates[0]["source_checksum"]),
            "source_url": str(candidates[0]["source_url"]),
            "current_status": str(candidates[0]["verification_status"]),
            "review_decision": "",
            "approved_program_code": "",
            "reviewer_name": "",
            "review_date": "",
            "review_notes": "",
        }
    ]
    assert [row["candidate_title"] for row in conflict_rows] == ["Candidate A", "Candidate B"]
    assert all(row["resolution_decision"] == "" and row["authoritative_title"] == "" for row in conflict_rows)
    original = candidates_output.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        export_review_packet(candidates_path, conflicts_path, tmp_path / "review")
    assert candidates_output.read_text(encoding="utf-8") == original


def test_rvce_review_packet_requires_an_empty_output_directory(tmp_path) -> None:
    """Protect catalog evidence by rejecting a packet target containing unrelated retained material."""
    candidates = [json.loads((ROOT / "database" / "rvce_course_candidates.json").read_text(encoding="utf-8"))[0]]
    candidates_path = tmp_path / "candidates.json"
    conflicts_path = tmp_path / "conflicts.json"
    candidates_path.write_text(json.dumps(candidates), encoding="utf-8")
    conflicts_path.write_text(json.dumps([]), encoding="utf-8")
    output_dir = tmp_path / "mixed-evidence"
    output_dir.mkdir()
    (output_dir / "reviewer-notes.txt").write_text("retain", encoding="utf-8")

    with pytest.raises(FileExistsError, match="directory that is not empty"):
        export_review_packet(candidates_path, conflicts_path, output_dir)

    assert (output_dir / "reviewer-notes.txt").read_text(encoding="utf-8") == "retain"
    assert not (output_dir / "rvce-course-review.csv").exists()
