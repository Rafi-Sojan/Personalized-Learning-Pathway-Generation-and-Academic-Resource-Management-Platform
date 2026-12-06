"""Report legacy question-paper copies using read-only database and storage access."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, Table, create_engine, func, literal, select
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).resolve().parents[1]
for source_root in (ROOT, ROOT / "backend"):
    if str(source_root) not in sys.path:
        sys.path.insert(0, str(source_root))

from app.core.config import settings  # noqa: E402
from app.services.storage import storage  # noqa: E402
from ml.preprocessing.exam_pdf import exam_pdf_page_identity  # noqa: E402


def audit_engine(database_url: str) -> Engine:
    """Open an existing SQLite file read-only or select the PostgreSQL application database."""
    url = make_url(database_url)
    if url.get_backend_name() == "sqlite" and url.database and url.database != ":memory:":
        path = Path(url.database).resolve(strict=True)
        if not path.is_file():
            raise ValueError("The SQLite audit requires an existing database file")
        return create_engine("sqlite://", creator=lambda: sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True))
    if url.get_backend_name() == "postgresql":
        return create_engine(url)
    raise ValueError("The audit requires a file-backed SQLite or PostgreSQL database")


def duplicate_report(rows: Iterable[Mapping[str, Any]], read_source: Callable[[str], bytes]) -> dict[str, object]:
    """Group binary matches and page matches within a course, keeping read failures visible."""
    matches: dict[tuple[str, str, str], list[dict[str, object]]] = defaultdict(list)
    unreadable = []
    checked = 0
    for row in rows:
        checked += 1
        paper = {key: row[key] for key in ("resource_id", "title", "question_count", "verified_count")}
        checksum = row["checksum"]
        pages = row["exam_page_identity"]
        raw_identity = hashlib.sha256(f"raw-pdf:{checksum}".encode()).hexdigest()
        if pages == raw_identity:
            pages = None
        if row["exam_page_identity"] is None:
            try:
                if not row["storage_key"]:
                    raise FileNotFoundError
                data = read_source(row["storage_key"])
                observed_checksum = hashlib.sha256(data).hexdigest()
                if checksum and observed_checksum != checksum:
                    unreadable.append({"resource_id": row["resource_id"], "reason": "checksum_mismatch"})
                else:
                    checksum = observed_checksum
                    pages = exam_pdf_page_identity(data)
                    if pages is None:
                        unreadable.append({"resource_id": row["resource_id"], "reason": "pages_unavailable"})
            except Exception as error:
                unreadable.append({"resource_id": row["resource_id"], "reason": type(error).__name__})
        for kind, fingerprint in (("byte_checksum", checksum), ("page_fingerprint", pages)):
            if fingerprint:
                matches[row["course_id"], kind, fingerprint].append(paper)

    groups = [
        {"course_id": course_id, "basis": basis, "papers": papers}
        for (course_id, basis, _), papers in sorted(matches.items()) if len(papers) > 1
    ]
    return {"papers_checked": checked, "duplicate_groups": groups, "legacy_sources_with_issues": unreadable}


def audit_papers(engine: Engine, course_id: str | None) -> dict[str, object]:
    """Read paper and review totals from current or pre-fingerprint schemas."""
    with engine.connect() as connection:
        if connection.dialect.name == "postgresql":
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
        metadata = MetaData()
        papers = Table("academic_resources", metadata, autoload_with=connection, resolve_fks=False)
        questions = Table("historical_exam_questions", metadata, autoload_with=connection, resolve_fks=False)
        review_counts = select(
            questions.c.source_resource_id,
            func.count().label("question_count"),
            func.count().filter(questions.c.review_status == "verified").label("verified_count"),
        ).group_by(questions.c.source_resource_id).subquery()
        identity = papers.c.get("exam_page_identity", literal(None))
        query = select(
            papers.c.id.label("resource_id"), papers.c.course_id, papers.c.title, papers.c.checksum,
            papers.c.storage_key, identity.label("exam_page_identity"),
            func.coalesce(review_counts.c.question_count, 0).label("question_count"),
            func.coalesce(review_counts.c.verified_count, 0).label("verified_count"),
        ).outerjoin(review_counts, review_counts.c.source_resource_id == papers.c.id).where(
            papers.c.kind == "historical_exam_pdf", papers.c.course_id.is_not(None),
        ).order_by(papers.c.course_id, papers.c.created_at, papers.c.id)
        if course_id is not None:
            query = query.where(papers.c.course_id == course_id)
        rows = connection.execute(query).mappings().all()
    return duplicate_report(rows, storage.read_bytes)


def main() -> int:
    """Print private review evidence without applying a merge, deletion, or review decision."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--course-id", help="Limit the audit to one existing course")
    args = parser.parse_args()
    try:
        engine = audit_engine(settings.database_url)
        try:
            report = audit_papers(engine, args.course_id)
        finally:
            engine.dispose()
    except (OSError, SQLAlchemyError, ValueError) as error:
        parser.exit(2, f"Paper audit could not read the configured database ({type(error).__name__}).\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
