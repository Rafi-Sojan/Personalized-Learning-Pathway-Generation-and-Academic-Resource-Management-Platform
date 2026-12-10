
from dataclasses import replace
from datetime import timedelta
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.v1 import exams
from app.api.v1 import syllabus
from app.db.session import SessionLocal
from app.main import app
from app.models import Resource, utc_now
from app.services import document_processing as dp


@pytest.mark.parametrize("old_worker_fails", [False, True])
def test_reclaimed_worker_preserves_replacement_result(monkeypatch, old_worker_fails):
    """A delayed extraction must leave the replacement worker's state and bytes intact."""
    key = f"{uuid4()}.pdf"
    dp.storage.put_bytes(key, b"synthetic source")
    with SessionLocal() as db:
        row = Resource(title="test.pdf", kind="pdf", storage_key=key, processing_status="queued")
        db.add(row)
        db.commit()
        resource_id = row.id

    def replacement_extract(_upload, output):
        """Produce distinguishable bytes for the second attempt."""
        output.write_bytes(b"replacement")
        return 11

    def delayed_extract(_upload, output):
        """Let the replacement finish before returning the old attempt's result."""
        with SessionLocal() as db:
            db.get(Resource, resource_id).processing_started_at = utc_now() - timedelta(days=1)
            db.commit()
        assert dp.recover_stale_resources() >= 1
        monkeypatch.setattr(dp, "process_pdf", replacement_extract)
        assert dp.process_resource_by_id(resource_id)
        if old_worker_fails:
            raise ValueError("old attempt failed")
        output.write_bytes(b"old attempt")
        return 11

    monkeypatch.setattr(dp, "settings", replace(dp.settings, document_retry_delay_seconds=0))
    monkeypatch.setattr(dp, "process_pdf", delayed_extract)
    assert not dp.process_resource_by_id(resource_id)
    with SessionLocal() as db:
        result = db.get(Resource, resource_id)
        assert (result.processing_status, result.processing_attempts, result.processing_error) == ("processed", 2, None)
        assert dp.storage.read_bytes(result.processed_key) == b"replacement"


def test_mixed_pdf_ocr_only_scanned_page(tmp_path, monkeypatch):
    """Verify that only pages without extractable text receive OCR."""

    fitz = pytest.importorskip("fitz")

    upload = tmp_path / "mixed.pdf"
    output = tmp_path / "processed.txt"

    # Step 1: Create a two-page test PDF.
    document = fitz.open()

    first = document.new_page()
    first.insert_text(
        (72, 72),
        "Unit 1: Introduction to Artificial Intelligence",
    )

    # Page 2 contains no selectable text.
    document.new_page()

    document.save(str(upload))
    document.close()

    # Step 2: Configure processing limits.
    monkeypatch.setattr(
        dp,
        "settings",
        SimpleNamespace(
            max_upload_bytes=25 * 1024 * 1024,
            max_pdf_pages=200,
            max_extracted_text_chars=10000,
            ocr_enabled=True,
        ),
    )

    # Step 3: Mock OCR to avoid requiring Tesseract.
    called: list[int] = []

    def fake_ocr(path, page_numbers, max_chars):
        """Return synthetic OCR text and track selected pages."""
        called.extend(page_numbers)
        return {2: "Unit 2: Search Algorithms"}

    monkeypatch.setattr(
        dp,
        "run_pdf_ocr_pages",
        fake_ocr,
    )

    # Step 4: Process the PDF.
    dp.process_pdf(upload, output)

    text = output.read_text(encoding="utf-8")

    # Step 5: Verify selective OCR.
    assert called == [2]

    # Verify both page markers are preserved.
    assert "[[PAGE 1]]" in text
    assert "[[PAGE 2]]" in text

    # Verify both extraction methods contribute text.
    assert "Introduction to Artificial Intelligence" in text
    assert "Unit 2: Search Algorithms" in text


@pytest.mark.skipif(os.getenv("OCR_RUNTIME_TESTS") != "1", reason="Requires the OCR runtime image")
def test_real_ocr_mixed_exam_and_syllabus_worker(tmp_path, monkeypatch):
    """Exercise the real Tesseract binary from both the exam API and worker extraction path."""
    import fitz

    source = tmp_path / "mixed-ocr.pdf"
    with fitz.open() as packet, fitz.open() as raster_source:
        digital = packet.new_page()
        digital.insert_text(
            (65, 80), "CIE 1 Question Paper\nCourse code: OCR101\nPART B\n1. Define a binary tree.",
            fontsize=18,
        )
        for printed in (
            "2. Explain binary search trees. (5 marks)",
            "CIE 1 - Scheme and Solutions\n1. Marking guidance for the answer.",
        ):
            scan = raster_source.new_page()
            scan.insert_text((65, 80), printed, fontsize=18)
            raster = scan.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            page = packet.new_page()
            page.insert_image(page.rect, pixmap=raster)
            assert page.get_text().strip() == ""
        packet.save(source, deflate=True)

    monkeypatch.setattr(exams, "settings", replace(exams.settings, ocr_enabled=True))
    monkeypatch.setattr(dp, "settings", replace(dp.settings, ocr_enabled=True))
    with TestClient(app) as client, source.open("rb") as stream:
        registration = client.post("/api/v1/auth/register", json={
            "email": f"ocr-runtime-{uuid4().hex}@example.com", "name": "OCR Runtime", "password": "ocr-runtime-password",
        })
        assert registration.status_code == 201
        headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
        course = client.post("/api/v1/courses", headers=headers, json={
            "code": "OCR101", "title": "OCR Runtime Check", "description": "",
        })
        assert course.status_code == 201
        imported = client.post(
            "/api/v1/exams/import-pdf", headers=headers, params={"course_id": course.json()["id"]},
            data={"source": "Runtime fixture", "exam_year": "2026", "assessment_type": "unknown"},
            files={"file": (source.name, stream, "application/pdf")},
        )
        assert imported.status_code == 201, imported.text
        rows = imported.json()
        assert [(row["source_page"], row["question_number"], row["assessment_type"]) for row in rows] == [
            (1, "1", "test"), (2, "2", "test"),
        ]
        assert all(row["review_status"] == "pending_review" for row in rows)
        assert "binary search trees" in rows[1]["prompt"].lower()

    processed = tmp_path / "mixed-ocr.txt"
    dp.process_pdf(source, processed)
    text = processed.read_text(encoding="utf-8")
    assert "Define a binary tree." in text
    assert "binary search trees" in text.lower()
    assert "[[PAGE 3]]" in text


def test_processing_rejects_oversized_extracted_text_without_writing_a_partial_file(tmp_path, monkeypatch):
    """Fail closed when the character cap would otherwise hide syllabus content."""
    upload = tmp_path / "oversized.pdf"
    output = tmp_path / "processed.txt"
    upload.write_bytes(b"%PDF-1.7 synthetic")
    monkeypatch.setattr(
        dp,
        "settings",
        SimpleNamespace(
            max_upload_bytes=25 * 1024 * 1024,
            max_pdf_pages=200,
            max_extracted_text_chars=20,
            ocr_enabled=False,
        ),
    )
    monkeypatch.setattr(
        dp,
        "PdfReader",
        lambda *_args, **_kwargs: SimpleNamespace(
            is_encrypted=False,
            pages=[SimpleNamespace(extract_text=lambda: "Unit I: " + "a" * 40)],
        ),
    )
    with pytest.raises(ValueError, match="character limit"):
        dp.process_pdf(upload, output)
    assert not output.exists()


def test_worker_mode_does_not_restart_a_claimed_syllabus(monkeypatch):
    """Leave worker-owned processing to the durable queue and preserve an existing lease."""
    monkeypatch.setattr(syllabus, "settings", replace(syllabus.settings, document_processing_mode="worker"))
    with TestClient(app) as client:
        user = client.post("/api/v1/auth/register", json={
            "email": f"worker-{uuid4().hex}@example.com", "name": "Worker Learner", "password": "worker-test-password",
        })
        assert user.status_code == 201
        headers = {"Authorization": f"Bearer {user.json()['access_token']}"}
        course = client.post("/api/v1/courses", headers=headers, json={
            "code": "QUEUE101", "title": "Worker Queue", "description": "",
        })
        assert course.status_code == 201
        course_id = course.json()["id"]
        uploaded = client.post(
            "/api/v1/syllabus/sources/upload", headers=headers, params={"course_id": course_id},
            files={"file": ("queue.pdf", b"%PDF-1.7 test fixture", "application/pdf")},
        )
        assert uploaded.status_code == 201
        resource_id = uploaded.json()["id"]
        url = f"/api/v1/syllabus/sources/{resource_id}/process"
        assert client.post(url, headers=headers).json()["processing_status"] == "queued"

        claimed_at = utc_now()
        with SessionLocal() as db:
            row = db.get(Resource, resource_id)
            assert row.processing_status == "queued"
            row.processing_status = "processing"
            row.processing_attempts = 2
            row.processing_started_at = claimed_at
            db.commit()

        repeated = client.post(url, headers=headers)
        assert repeated.status_code == 200
        assert repeated.json()["processing_status"] == "processing"
        assert repeated.json()["processing_attempts"] == 2
        metrics = client.get("/metrics").text
        assert 'roadmap_document_resources{state="processing"} 1' in metrics
        assert f"roadmap_document_oldest_active_start_seconds {claimed_at.timestamp()}" in metrics
        with SessionLocal() as db:
            lease = db.get(Resource, resource_id).processing_started_at
            assert lease.replace(tzinfo=claimed_at.tzinfo) == claimed_at
