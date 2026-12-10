"""Local validation and preflight tests for the RVCE catalog command-line tools."""

import io
import json
import sys
from pathlib import Path

import pytest

from scripts import import_rvce_candidates as importer
from scripts import validate_rvce_courses as validator


CANDIDATES = Path(__file__).resolve().parents[1] / "database" / "rvce_course_candidates.json"


@pytest.fixture
def candidates():
    """Load a fresh copy of the shipped candidate records for each test."""
    return json.loads(CANDIDATES.read_text(encoding="utf-8"))


def test_shipped_candidates_and_empty_handoff_validate(candidates):
    """Accept both the 207 shipped candidates and an empty handoff."""
    assert len(candidates) == 207
    assert validator.validate_rows(candidates) == []
    assert validator.validate_rows([]) == []


def test_non_object_rows_report_their_position_and_validation_continues(candidates):
    """Report malformed rows by position and continue checking subsequent rows."""
    errors = validator.validate_rows([None, [], candidates[0], {}])
    assert len(errors) == 3
    assert "row 1" in errors[0] and "object" in errors[0]
    assert "row 2" in errors[1] and "object" in errors[1]
    assert "row 4" in errors[2] and "missing" in errors[2]


@pytest.mark.parametrize(("field", "value"), [
    ("scheme_year", []), ("scheme_year", "2022"), ("semester", {}), ("semester", True),
    ("source_page", True), ("source_page", 9999), ("program_code", None),
    ("verification_status", {}), ("source_filename", []), ("source_url", None),
    ("source_checksum", "g" * 64), ("credits", True), ("credits", 0), ("credits", 21),
    ("credits", float("nan")), ("credits", float("inf")), ("contact_hours", False),
    ("contact_hours", -1), ("contact_hours", 101), ("title", 42), ("title", "  "),
    ("title", "x" * 241), ("course_code", ["AI233AI"]), ("course_code", "X"),
    ("category", {}), ("prerequisites", "AI101"), ("outcomes", [None]), ("typo", 3),
])
def test_invalid_values_produce_row_and_field_errors(candidates, field, value):
    """Identify the offending row and field for each invalid value or unknown field."""
    errors = validator.validate_rows([candidates[0], {**candidates[1], field: value}])
    assert any("row 2" in error and field in error for error in errors), errors


@pytest.mark.parametrize("status", ["academic_verified", "rejected"])
def test_general_validation_accepts_reviewed_records(candidates, status):
    """Accept approved and rejected records during general catalog validation."""
    assert validator.validate_rows([{**candidates[0], "verification_status": status}]) == []


def configure_import(monkeypatch, path, batch_size):
    """Configure the import CLI and capture its outgoing requests in memory."""
    monkeypatch.setattr(sys, "argv", [
        "import_rvce_candidates.py", "--records", str(path), "--token", "test-token",
        "--batch-size", str(batch_size),
    ])
    requests = []

    def send(request, timeout):
        """Record the request and echo its batch as the API response."""
        requests.append(request)
        return io.BytesIO(request.data)

    monkeypatch.setattr(importer, "urlopen", send)
    return requests


@pytest.mark.parametrize(("change", "error"), [
    ({"credits": True}, "credits"),
    ({"verification_status": "academic_verified"}, "pending_review"),
    ({"verification_status": "rejected"}, "pending_review"),
    ({"program_code": "aiml", "course_code": "ai233ai"}, "duplicate"),
])
def test_invalid_later_batch_prevents_every_request(candidates, tmp_path, monkeypatch, change, error):
    """Reject a bad second batch before sending the valid first batch."""
    path = tmp_path / "records.json"
    path.write_text(json.dumps([candidates[0], {**candidates[1], **change}]), encoding="utf-8")
    requests = configure_import(monkeypatch, path, batch_size=1)
    with pytest.raises(SystemExit) as exc:
        importer.main()
    assert "row 2" in str(exc.value) and error in str(exc.value)
    assert requests == []


@pytest.mark.parametrize(("contents", "error"), [("{}", "JSON array"), ("[", "JSON")])
def test_bad_document_fails_cleanly_in_both_commands(tmp_path, monkeypatch, capsys, contents, error):
    """Check that both commands diagnose malformed JSON and non-array input."""
    path = tmp_path / "records.json"
    path.write_text(contents, encoding="utf-8")
    requests = configure_import(monkeypatch, path, batch_size=1)
    with pytest.raises(SystemExit, match=error):
        importer.main()
    assert requests == []

    monkeypatch.setattr(sys, "argv", ["validate_rvce_courses.py", str(path)])
    assert validator.main() == 1
    assert error in capsys.readouterr().out


def test_valid_file_is_sent_in_order_with_partial_final_batch(candidates, tmp_path, monkeypatch, capsys):
    """Check that authenticated batches preserve input order through the final partial batch."""
    rows = candidates[:3]
    path = tmp_path / "records.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    requests = configure_import(monkeypatch, path, batch_size=2)
    assert importer.main() == 0
    assert [json.loads(request.data) for request in requests] == [rows[:2], rows[2:]]
    assert all(request.get_method() == "POST" for request in requests)
    assert all(request.get_header("Authorization") == "Bearer test-token" for request in requests)
    assert "Imported 3" in capsys.readouterr().out
