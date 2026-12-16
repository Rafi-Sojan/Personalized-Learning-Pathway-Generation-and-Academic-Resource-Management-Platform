"""Offline RVCE coverage, provenance, and unresolved academic decision checks."""

import hashlib
import json
import sys
from collections import Counter

import pytest

from scripts import review_rvce_catalog as review


CANDIDATES = review.DATA / "rvce_course_candidates.json"
CONFLICTS = review.DATA / "rvce_course_conflicts.json"


def test_shipped_review_reconciles_every_candidate_and_quarantined_page():
    """Check the actual snapshot against independently counted scopes and worksheet identities."""
    report = review.review_catalog()
    assert report == review.review_catalog()
    assert report["input_sha256"]["candidates"] == hashlib.sha256(CANDIDATES.read_bytes()).hexdigest()
    assert report["counts"] == {
        "inventory_documents": 8, "inventory_cells": 16, "cells_with_candidates": 16,
        "cells_outside_document_matrix": 6, "pending_candidates": 207, "branch_candidates": 137,
        "first_year_unmapped": 70, "conflict_rows": 2, "conflict_groups": 1, "title_semester_checks": 28,
    }
    assert report["requested_scope"] == []
    rows = report["branch_review"] + report["first_year_review"]
    keys = [key for cell in report["coverage"] for key in cell["candidate_keys"]]
    assert len(keys) == len(set(keys)) == 207
    assert sorted(keys) == sorted(row["candidate_key"] for row in rows)
    flagged = report["title_semester_review_keys"]
    assert [key for key in flagged if not key.startswith("BE-UNMAPPED:2022:1:")] == ["BT:2022:3:ME232TB"]
    assert all(row["title"].startswith("/") for row in rows if row["candidate_key"] in flagged)
    assert all(row["current_status"] == "pending_review" and not row["review_decision"] for row in rows)
    assert Counter((row["scheme_year"], row["semester"]) for row in report["first_year_review"]) == {
        ("2022", "1"): 40, ("2022", "2"): 10, ("2025", "1"): 11, ("2025", "2"): 9,
    }
    assert all(row["program_code"] == "BE-UNMAPPED" and not row["approved_program_code"]
               for row in report["first_year_review"])
    assert all(row["source_filename"] and int(row["source_page"]) > 0 and len(row["source_checksum"]) == 64
               for row in rows)
    conflict_key = "CV:2025:4:CV247TAE"
    assert conflict_key not in keys
    alternatives = report["conflict_review"][conflict_key]
    assert {(row["source_page"], row["candidate_title"]) for row in alternatives} == {
        ("65", "Smart and Sustainable Cities"), ("67", "Advanced Concrete Technologies"),
    }
    assert all(not row["authoritative_title"] and not row["resolution_decision"] for row in alternatives)
    assert sum(cell["conflict_rows"] for cell in report["coverage"]) == 2


def test_scope_comparison_separates_absence_unmapped_and_quarantine():
    """A comparison cannot assign a common pool, inflate counts through aliases, or count a conflict."""
    scopes = ("CS:2022:1", "CSE:2022:1", "CS:2022:5", "CV:2025:4")
    first, missing, civil = review.review_catalog(scopes=scopes)["requested_scope"]
    assert first["program_code"] == "CS" and first["branch_candidates"] == 0
    assert first["unmapped_pool"] == 40 and first["actions"] == ["review_stream_table"]
    assert missing["actions"] == ["obtain_authorized_source"] and missing["unmapped_pool"] == 0
    assert civil["branch_candidates"] == 10
    assert civil["actions"] == ["review_candidates", "resolve_conflict", "reconcile_document_matrix"]


@pytest.mark.parametrize("scope", ["XX:2022:1", "CS:2025:3", "AI:2022:9", "BE-UNMAPPED:2022:1", "CS:2022"])
def test_unsupported_comparison_fails(scope):
    """Keep malformed or unsupported comparisons out of apparent source gaps."""
    with pytest.raises(ValueError, match="scope|PROGRAM"):
        review.review_catalog(scopes=(scope,))


def test_empty_extraction_keeps_inventory_cells(tmp_path):
    """Show a real inventory with no extracted courses separately from missing source documents."""
    empty = tmp_path / "empty.json"
    empty.write_text("[]", encoding="utf-8")
    report = review.review_catalog(empty, empty, ("AI:2022:3",))
    assert report["counts"]["cells_with_candidates"] == 0
    assert len(report["coverage"]) == 16
    assert report["requested_scope"][0]["actions"] == ["check_empty_extraction"]


@pytest.mark.parametrize(("change", "error"), [
    ({"verification_status": "academic_verified"}, "pending_review"),
    ({"source_checksum": "0" * 64}, "source_checksum"),
    ({"source_page": 82}, "source_page"),
    ({"source_url": "invalid"}, "source_url"),
    ({"program_code": "BT"}, "inventory scope"),
    ({"scheme_year": 2022}, "inventory scope"),
    ({"semester": 5}, "inventory scope"),
    ({"title": " advanced  CONCRETE technologies "}, "competing titles"),
])
def test_quarantined_rows_require_consistent_pending_evidence(tmp_path, change, error):
    """Validate both alternatives, including changes still permitted by the broader course schema."""
    conflicts = json.loads(CONFLICTS.read_bytes())
    conflicts[0].update(change)
    path = tmp_path / "conflicts.json"
    path.write_text(json.dumps(conflicts), encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        review.review_catalog(conflicts_path=path)


def test_quarantine_cannot_leak_into_candidate_counts(tmp_path):
    """Reject even one candidate sharing a normalized conflict identity."""
    row = json.loads(CONFLICTS.read_bytes())[0]
    path = tmp_path / "overlap.json"
    path.write_text(json.dumps([{**row, "course_code": row["course_code"].lower()}]), encoding="utf-8")
    with pytest.raises(ValueError, match="also present"):
        review.review_catalog(candidates_path=path)


def test_cli_never_prints_partial_report_for_duplicate_candidates(tmp_path, monkeypatch, capsys):
    """Leave the input unchanged and send failure diagnostics only to stderr."""
    row = json.loads(CANDIDATES.read_bytes())[0]
    path = tmp_path / "duplicates.json"
    contents = json.dumps([row, row])
    path.write_text(contents, encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["review_rvce_catalog.py", "--candidates", str(path)])
    assert review.main() == 1
    output = capsys.readouterr()
    assert not output.out and "duplicate course identity" in output.err
    assert path.read_text(encoding="utf-8") == contents


def test_summary_keeps_counts_and_scope_without_worksheet_rows(monkeypatch, capsys):
    """Support a compact diagnostic run without exporting private worksheets."""
    monkeypatch.setattr(sys, "argv", ["review_rvce_catalog.py", "--summary", "--scope", "AIML:2022:3"])
    assert review.main() == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["counts"]["pending_candidates"] == 207
    assert summary["requested_scope"][0]["branch_candidates"] == 8
    assert "candidate_keys" not in summary["coverage"][0]
    assert not {"first_year_review", "branch_review", "conflict_review"} & summary.keys()
