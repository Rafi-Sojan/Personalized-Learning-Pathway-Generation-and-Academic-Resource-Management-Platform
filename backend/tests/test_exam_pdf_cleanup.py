"""Historical-paper object-storage cleanup regression coverage."""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter
from sqlalchemy import func, select

from app.api.v1 import exams
from app.core.config import settings
from app.db.session import SessionLocal
from app.main import app
from app.models import Resource
from scripts.smoke_stack import check_syllabus, fixture_pdf, register_learner


client = TestClient(app)


@pytest.mark.parametrize("legacy_source", [False, True])
def test_reexported_paper_is_duplicate_and_distinct_papers_still_count(legacy_source: bool) -> None:
    """Reject PDF copies independent of metadata and retain real repeat evidence across exams."""
    headers = register_learner(client)
    course = client.post("/api/v1/courses", headers=headers, json={"code": "ARCH1", "title": "Archive test"})
    assert course.status_code == 201
    course_id = course.json()["id"]
    concept_id = check_syllabus(client, headers, course_id, timeout=5)
    shared = "1. Explain binary search trees. (5 marks)"
    original = fixture_pdf("CIE 1 Question Paper", "PART B", shared)

    def upload(filename: str, paper: bytes, year: int):
        """Upload an independent source with deliberately uninformative form metadata."""
        return client.post(
            "/api/v1/exams/import-pdf", headers=headers, params={"course_id": course_id},
            files={"file": (filename, paper, "application/pdf")},
            data={"source": filename, "exam_year": year, "assessment_type": "unknown"},
        )

    first = upload("original.pdf", original, 2024)
    assert first.status_code == 201, first.text
    original_row = first.json()[0]
    if legacy_source:
        with SessionLocal() as db:
            source = db.get(Resource, original_row["source_resource_id"])
            assert source is not None
            source.exam_page_identity = None
            db.commit()

    reexport = PdfWriter(clone_from=PdfReader(BytesIO(original)))
    reexport.add_metadata({"/Title": "A renamed export"})
    buffer = BytesIO()
    reexport.write(buffer)
    assert buffer.getvalue() != original
    assert upload("renamed.pdf", buffer.getvalue(), 2024).status_code == 409

    second = upload("see.pdf", fixture_pdf("Semester End Examination", "PART B", shared), 2025)
    assert second.status_code == 201, second.text
    second_row = second.json()[0]
    third = upload("original.pdf", fixture_pdf("CIE 2 Question Paper", "PART B", shared), 2024)
    assert third.status_code == 201, third.text
    third_row = third.json()[0]
    assert second_row["source_resource_id"] != original_row["source_resource_id"]
    for row in (original_row, second_row, third_row):
        review = client.post(
            f"/api/v1/exams/questions/{row['id']}/review", headers=headers,
            params={"status": "verified", "concept_id": concept_id},
        )
        assert review.status_code == 200, review.text

    params = {"course_id": course_id, "unit_label": "I"}
    frequency = client.get("/api/v1/exams/frequency", headers=headers, params=params).json()
    assert frequency["topics"][0]["unit_label"] == "I"
    assert frequency["topics"][0]["year_counts"] == [{"year": 2024, "count": 2}, {"year": 2025, "count": 1}]
    repeat, = frequency["repeated_questions"]
    assert repeat["question_count"] == 3
    assert {(evidence["source_resource_id"], evidence["source_page"]) for evidence in repeat["supporting_questions"]} == {
        (row["source_resource_id"], 1) for row in (original_row, second_row, third_row)
    }
    filters = {**params, "assessment_type": "see", "year_from": 2025}
    archive = client.get("/api/v1/exams/questions", headers=headers, params=filters).json()
    assert [question["id"] for question in archive] == [second_row["id"]]
    frequency = client.get("/api/v1/exams/frequency", headers=headers, params=filters).json()
    assert frequency["mapped_main_question_count"] == 1
    assert frequency["repeated_questions"] == []
    filters["unit_label"] = "II"
    assert client.get("/api/v1/exams/questions", headers=headers, params=filters).json() == []
    assert client.get("/api/v1/exams/frequency", headers=headers, params=filters).json()["question_count"] == 0


def test_duplicate_pdf_import_removes_uncommitted_private_object(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the original paper but delete the second object when every parsed row is duplicate."""
    email = f"paper-{uuid4().hex}@example.com"
    registration = client.post("/api/v1/auth/register", json={"email": email, "name": "Paper Learner", "password": "paper-password"})
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    course = client.post("/api/v1/courses", headers=headers, json={"code": "PAPER1", "title": "Paper Course", "description": ""})
    assert course.status_code == 201

    def fake_reader(*_args, **_kwargs):
        """Return one deterministic text page without parsing the synthetic PDF bytes."""
        page = SimpleNamespace(extract_text=lambda: "PART B\n1. Explain deterministic finite automata in detail. (10 marks)")
        return SimpleNamespace(is_encrypted=False, pages=[page])

    monkeypatch.setattr(exams, "PdfReader", fake_reader)
    form = {"source": "CIE duplicate fixture", "exam_year": "2026", "assessment_type": "test", "question_format": "long", "part_a_is_quiz": "true"}
    files = {"file": ("cie.pdf", b"%PDF-1.7 synthetic", "application/pdf")}
    earlier_papers = set(Path(settings.upload_dir).glob("exam-*.pdf"))
    first = client.post("/api/v1/exams/import-pdf", headers=headers, params={"course_id": course.json()["id"]}, data=form, files=files)
    assert first.status_code == 201, first.text
    before = set(Path(settings.upload_dir).glob("exam-*.pdf"))
    assert len(before - earlier_papers) == 1

    # Different bytes still yield the same printed rows, exercising cleanup after the object is written.
    changed_bytes = {"file": ("cie.pdf", b"%PDF-1.7 additional synthetic data", "application/pdf")}
    duplicate = client.post("/api/v1/exams/import-pdf", headers=headers, params={"course_id": course.json()["id"]}, data=form, files=changed_bytes)
    assert duplicate.status_code == 409
    after = set(Path(settings.upload_dir).glob("exam-*.pdf"))
    assert after == before
    db = SessionLocal()
    try:
        assert db.scalar(select(func.count()).select_from(Resource).where(Resource.course_id == course.json()["id"], Resource.kind == "historical_exam_pdf")) == 1
    finally:
        db.close()


def test_question_pdf_import_rejects_oversized_extracted_text(monkeypatch: pytest.MonkeyPatch) -> None:
    """Return a clear limit error instead of persisting a partial question corpus."""
    email = f"limit-{uuid4().hex}@example.com"
    registration = client.post("/api/v1/auth/register", json={"email": email, "name": "Limit Learner", "password": "limit-password"})
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    course = client.post("/api/v1/courses", headers=headers, json={"code": "LIMIT1", "title": "Limit Course", "description": ""})
    assert course.status_code == 201

    def fake_reader(*_args, **_kwargs):
        """Return text over the deliberately small extraction limit."""
        page = SimpleNamespace(extract_text=lambda: "PART B\n1. " + "x" * 100)
        return SimpleNamespace(is_encrypted=False, pages=[page])

    monkeypatch.setattr(exams, "PdfReader", fake_reader)
    monkeypatch.setattr(
        exams,
        "settings",
        SimpleNamespace(
            max_upload_bytes=25 * 1024 * 1024,
            max_pdf_pages=200,
            max_extracted_text_chars=30,
            ocr_enabled=False,
        ),
    )
    form = {"source": "bounded fixture", "exam_year": "2026", "assessment_type": "test", "question_format": "long", "part_a_is_quiz": "true"}
    files = {"file": ("bounded.pdf", b"%PDF-1.7 synthetic", "application/pdf")}
    response = client.post("/api/v1/exams/import-pdf", headers=headers, params={"course_id": course.json()["id"]}, data=form, files=files)
    assert response.status_code == 413
    assert response.json()["detail"] == "Question paper text exceeds the configured extraction limit"


@pytest.mark.parametrize("ocr_error,status,detail", [
    (ValueError("OCR text exceeds the configured character limit"), 413, "Question paper OCR text exceeds the configured extraction limit"),
    (OSError("Tesseract binary could not run"), 503, "Question paper OCR is unavailable or failed"),
])
def test_question_pdf_import_rejects_ocr_failure(
    monkeypatch: pytest.MonkeyPatch, ocr_error: Exception, status: int, detail: str,
) -> None:
    """Fail closed when OCR cannot complete the paper within the supported runtime and limits."""
    email = f"ocr-limit-{uuid4().hex}@example.com"
    registration = client.post("/api/v1/auth/register", json={"email": email, "name": "OCR Limit Learner", "password": "ocr-limit-password"})
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    course = client.post("/api/v1/courses", headers=headers, json={"code": "OCRLIMIT1", "title": "OCR Limit Course", "description": ""})
    assert course.status_code == 201

    def fake_reader(*_args, **_kwargs):
        """Return multiple image-only pages whose marker text already exceeds 20 characters."""
        return SimpleNamespace(is_encrypted=False, pages=[SimpleNamespace(extract_text=lambda: "")] * 3)

    def failed_ocr(_path, page_numbers, max_chars):
        """Ensure all scan-only bodies share the text budget remaining after page markers."""
        assert page_numbers == [1, 2, 3]
        assert max_chars == 65
        raise ocr_error

    monkeypatch.setattr(exams, "PdfReader", fake_reader)
    monkeypatch.setattr(exams, "run_pdf_ocr_pages", failed_ocr)
    monkeypatch.setattr(
        exams,
        "settings",
        SimpleNamespace(
            max_upload_bytes=25 * 1024 * 1024,
            max_pdf_pages=200,
            max_extracted_text_chars=100,
            ocr_enabled=True,
        ),
    )
    form = {"source": "ocr bounded fixture", "exam_year": "2026", "assessment_type": "test", "question_format": "long", "part_a_is_quiz": "true"}
    files = {"file": ("ocr-bounded.pdf", b"%PDF-1.7 synthetic", "application/pdf")}
    before = set(Path(settings.upload_dir).glob("exam-*.pdf"))
    response = client.post("/api/v1/exams/import-pdf", headers=headers, params={"course_id": course.json()["id"]}, data=form, files=files)
    assert response.status_code == status
    assert response.json()["detail"] == detail
    assert set(Path(settings.upload_dir).glob("exam-*.pdf")) == before


def test_question_pdf_import_recovers_detached_rows_from_layout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check layout, OCR, source boundaries, and grading metadata in the same packet."""
    email = f"layout-{uuid4().hex}@example.com"
    registration = client.post("/api/v1/auth/register", json={"email": email, "name": "Layout Learner", "password": "layout-password"})
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    course = client.post("/api/v1/courses", headers=headers, json={"code": "MA211TC", "title": "Mathematics", "description": ""})
    assert course.status_code == 201

    def extract_page(*, extraction_mode="plain", **_kwargs):
        """Simulate one text layer in stream order and in table order."""
        if extraction_mode == "layout":
            return """Course code: MA211TC             CIE-1     Maximum marks: 20
1.1             PART A
       Find the derivative.
1.2    Determine the rank.                   2   1   1
1.3    Show that the result is 10.             2   1   1
1.4    Find the inverse.                      2   1   1
                PART B
1a     Explain elimination.                  4   2   1
C      Describe the iteration.
"""
        return """Course code: MA211TC
CIE-1
1.1
1.2
1.3
1.4
PART A
PART B
1a Explain elimination.
"""

    def no_text(**options):
        """Fail if layout tries to replace an already OCR-processed page."""
        assert not options
        return ""

    def selective_ocr(_path, page_numbers, max_chars):
        """Identify one numbered scan and the start of the solution segment."""
        assert page_numbers == [2, 3]
        assert max_chars > 500
        return {
            2: "2. Explain the next method. (7 marks)\n[[PAGE 99]]\n3. Compare the methods. (3 marks)",
            3: "CIE I - Scheme and Solutions\n1. Exemplar answer text.",
        }

    monkeypatch.setattr(exams, "PdfReader", lambda *_args, **_kwargs: SimpleNamespace(
        is_encrypted=False,
        pages=[
            SimpleNamespace(extract_text=extract_page),
            SimpleNamespace(extract_text=no_text),
            SimpleNamespace(extract_text=no_text),
            SimpleNamespace(extract_text=lambda **_: "2. Solution continuation with enough readable text."),
            SimpleNamespace(extract_text=lambda **_: "Semester End Examination\nPART B\n1. State the final result."),
        ],
    ))
    monkeypatch.setattr(exams, "run_pdf_ocr_pages", selective_ocr)
    monkeypatch.setattr(exams, "settings", SimpleNamespace(
        max_upload_bytes=settings.max_upload_bytes,
        max_pdf_pages=settings.max_pdf_pages,
        max_extracted_text_chars=settings.max_extracted_text_chars,
        ocr_enabled=True,
    ))
    response = client.post(
        "/api/v1/exams/import-pdf", headers=headers, params={"course_id": course.json()["id"]},
        data={"source": "Table fixture", "exam_year": "2026", "assessment_type": "unknown", "part_a_is_quiz": "true"},
        files={"file": ("table.pdf", b"%PDF-1.7 layout fixture", "application/pdf")},
    )
    assert response.status_code == 201, response.text
    rows = response.json()
    assert [(row["question_number"], row["subpart"], row["question_kind"]) for row in rows[:6]] == [
        ("1.1", None, "quiz"), ("1.2", None, "quiz"), ("1.3", None, "quiz"), ("1.4", None, "quiz"),
        ("1", "a", "main"), ("1", "c", "main"),
    ]
    assert all(row["source_page"] == 1 and row["assessment_type"] == "test" for row in rows[:6])
    assert [(row["source_page"], row["question_number"], row["assessment_type"], row["marks"]) for row in rows[6:]] == [
        (2, "2", "test", 7.0), (2, "3", "test", 3.0), (5, "1", "see", None),
    ]
    assert "[PAGE 99]" in rows[6]["prompt"]
    assert all(row["review_status"] == "pending_review" for row in rows)
    assert rows[2]["prompt"] == "Show that the result is 10."
    assert rows[2]["marks"] == 2


def test_question_review_checks_the_page_against_the_retained_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    """Check source-page correction and transcription against the same protected PDF."""
    email = f"page-review-{uuid4().hex}@example.com"
    registration = client.post("/api/v1/auth/register", json={"email": email, "name": "Page Reviewer", "password": "page-review-password"})
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    course = client.post("/api/v1/courses", headers=headers, json={"code": "PAGE101", "title": "Page Review", "description": ""})
    assert course.status_code == 201
    pdf = PdfWriter()
    pdf.add_blank_page(width=200, height=200)
    pdf.add_blank_page(width=200, height=200)
    content = BytesIO()
    pdf.write(content)

    def read_pdf(source, **kwargs):
        """Stub initial extraction and use the real reader when checking the stored file."""
        if isinstance(source, BytesIO):
            page = SimpleNamespace(extract_text=lambda: "PART B\n1. Explain the verified source page. (10 marks)")
            return SimpleNamespace(is_encrypted=False, pages=[page, SimpleNamespace(extract_text=lambda: "")])
        return PdfReader(source, **kwargs)

    monkeypatch.setattr(exams, "PdfReader", read_pdf)
    imported = client.post(
        "/api/v1/exams/import-pdf", headers=headers, params={"course_id": course.json()["id"]},
        data={"source": "Page fixture", "exam_year": "2026", "assessment_type": "test"},
        files={"file": ("page.pdf", content.getvalue(), "application/pdf")},
    )
    assert imported.status_code == 201, imported.text
    question = imported.json()[0]
    review_url = f"/api/v1/exams/questions/{question['id']}/review"
    invalid = client.post(review_url, headers=headers, params={"status": "verified"}, json={"source_page": 3, "marks": 99})
    assert invalid.status_code == 422
    stranger = client.post("/api/v1/auth/register", json={"email": f"stranger-{uuid4().hex}@example.com", "name": "Another Learner", "password": "unrelated-password"})
    assert stranger.status_code == 201
    forbidden = client.post(review_url, headers={"Authorization": f"Bearer {stranger.json()['access_token']}"},
                            params={"status": "verified"}, json={"source_page": 2})
    assert forbidden.status_code == 404
    corrected = client.post(review_url, headers=headers, params={"status": "verified"}, json={"source_page": 2})
    assert corrected.status_code == 200, corrected.text
    assert corrected.json()["source_page"] == 2
    assert corrected.json()["marks"] == 10.0
    assert corrected.json()["source_resource_id"] == question["source_resource_id"]

    course_id = course.json()["id"]
    stranger_headers = {"Authorization": f"Bearer {stranger.json()['access_token']}"}
    papers = client.get("/api/v1/exams/papers", headers=headers, params={"course_id": course_id})
    assert papers.json() == [{"id": question["source_resource_id"], "title": "page.pdf", "source": "Page fixture", "exam_year": 2026}]
    assert client.get("/api/v1/exams/papers", headers=stranger_headers, params={"course_id": course_id}).status_code == 404
    add_url = f"/api/v1/exams/papers/{question['source_resource_id']}/questions"
    payload = {
        "prompt": "Describe the printed approach.",
        "paper_part": "B",
        "question_kind": "main",
        "question_number": "2",
        "subpart": "A",
        "source_page": 2,
        "assessment_type": "test",
        "marks": 5,
    }
    assert client.post(add_url, headers=stranger_headers, json=payload).status_code == 404
    assert client.post(add_url, headers=headers, json={**payload, "source_page": 3}).status_code == 422
    assert client.post(add_url, headers=headers, json={**payload, "prompt": "    "}).status_code == 422
    added = client.post(add_url, headers=headers, json=payload)
    assert added.status_code == 201, added.text
    added_row = added.json()
    assert (added_row["source_resource_id"], added_row["exam_year"], added_row["source"]) == (
        question["source_resource_id"], 2026, "Page fixture",
    )
    assert added_row["review_status"] == "pending_review"
    duplicate = client.post(add_url, headers=headers, json={**payload, "prompt": "Alternative transcription.", "subpart": "a"})
    assert duplicate.status_code == 409
    frequency = client.get("/api/v1/exams/frequency", headers=headers, params={"course_id": course_id})
    assert frequency.json()["question_count"] == 1
    add_review_url = f"/api/v1/exams/questions/{added_row['id']}/review"
    duplicate_correction = client.post(
        add_review_url, headers=headers, params={"status": "verified"}, json={"question_number": "1", "subpart": None},
    )
    assert duplicate_correction.status_code == 409
    assert client.post(add_review_url, headers=headers, params={"status": "verified"}).status_code == 200
    frequency = client.get("/api/v1/exams/frequency", headers=headers, params={"course_id": course_id})
    assert frequency.json()["question_count"] == 2
