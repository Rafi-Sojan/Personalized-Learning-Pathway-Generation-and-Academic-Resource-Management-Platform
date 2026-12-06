"""Verify read-only review of legacy paper copies and retained question status."""

from io import BytesIO
from pathlib import Path
import sqlite3

from pypdf import PdfReader, PdfWriter
import pytest

from scripts import audit_exam_duplicates
from scripts.smoke_stack import fixture_pdf


def test_duplicate_audit_of_pre_migration_papers_leaves_records_unchanged(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Report metadata-only PDF copies in one course and preserve another course's independent records."""
    paper = fixture_pdf("CIE 1 Question Paper", "1. Explain search trees.")
    writer = PdfWriter(clone_from=PdfReader(BytesIO(paper)))
    writer.add_metadata({"/Title": "A renamed export"})
    exported = BytesIO()
    writer.write(exported)
    assert exported.getvalue() != paper
    sources = {"first.pdf": paper, "reexport.pdf": exported.getvalue(), "other-course.pdf": paper}
    monkeypatch.setattr(audit_exam_duplicates.storage, "read_bytes", sources.__getitem__)

    database = tmp_path / "legacy.db"
    connection = sqlite3.connect(database)
    with connection:
        connection.executescript("""
            CREATE TABLE academic_resources (
                id TEXT PRIMARY KEY, course_id TEXT, title TEXT, checksum TEXT, storage_key TEXT, kind TEXT, created_at TEXT
            );
            CREATE TABLE historical_exam_questions (source_resource_id TEXT, review_status TEXT);
            INSERT INTO academic_resources VALUES
                ('first', 'course-a', 'First paper', NULL, 'first.pdf', 'historical_exam_pdf', '2024-01-01'),
                ('copy', 'course-a', 'Re-exported paper', NULL, 'reexport.pdf', 'historical_exam_pdf', '2024-01-02'),
                ('other', 'course-b', 'Other course', NULL, 'other-course.pdf', 'historical_exam_pdf', '2024-01-03');
            INSERT INTO historical_exam_questions VALUES ('first', 'verified'), ('copy', 'pending_review');
        """)
    connection.close()
    before = database.read_bytes()
    engine = audit_exam_duplicates.audit_engine(f"sqlite:///{database.as_posix()}")
    try:
        report = audit_exam_duplicates.audit_papers(engine, None)
        assert audit_exam_duplicates.audit_papers(engine, "course-b")["duplicate_groups"] == []
    finally:
        engine.dispose()

    assert report == {
        "papers_checked": 3,
        "duplicate_groups": [{"course_id": "course-a", "basis": "page_fingerprint", "papers": [
            {"resource_id": "first", "title": "First paper", "question_count": 1, "verified_count": 1},
            {"resource_id": "copy", "title": "Re-exported paper", "question_count": 1, "verified_count": 0},
        ]}],
        "legacy_sources_with_issues": [],
    }
    assert database.read_bytes() == before
