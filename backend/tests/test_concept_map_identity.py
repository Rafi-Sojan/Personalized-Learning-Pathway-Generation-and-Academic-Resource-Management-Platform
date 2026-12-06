"""End-to-end coverage for source-aware repeated syllabus labels."""

from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models import Concept, Resource
from app.services.storage import storage


client = TestClient(app)


def create_course() -> tuple[dict[str, str], str]:
    """Create an owned course for testing repeat imports."""
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"identity-{uuid4().hex}@example.com",
            "name": "Identity Learner",
            "password": "identity-password",
        },
    )
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    course_response = client.post(
        "/api/v1/courses",
        headers=headers,
        json={"code": "IDENT1", "title": "Identity Course", "description": ""},
    )
    assert course_response.status_code == 201
    return headers, course_response.json()["id"]


def test_same_topic_label_in_different_units_creates_distinct_nodes() -> None:
    """Keep repeated child labels attached to their own unit and parent concept."""
    headers, course_id = create_course()
    processed_key = f"processed/identity-{uuid4().hex}.txt"
    storage.put_bytes(
        processed_key,
        b"[[PAGE 1]]\nUNIT I\nGraphs: Applications\n[[PAGE 2]]\nUNIT II\nNeural Networks: Applications",
        content_type="text/plain",
    )
    db = SessionLocal()
    try:
        source = Resource(
            course_id=course_id,
            title="identity-syllabus.pdf",
            kind="syllabus_pdf",
            processed_key=processed_key,
            processing_status="processed",
        )
        db.add(source)
        db.commit()
        source_id = source.id
    finally:
        db.close()

    generated = client.post(f"/api/v1/syllabus/sources/{source_id}/generate-map", headers=headers)
    assert generated.status_code == 200, generated.text
    with SessionLocal() as db:
        applications = db.scalars(
            select(Concept).where(Concept.course_id == course_id, Concept.name == "Applications")
        ).all()
        assert len(applications) == 2
        assert {concept.unit_label for concept in applications} == {"I", "II"}
        assert len({concept.parent_concept_id for concept in applications}) == 2
        assert all(concept.parent_concept_id is not None for concept in applications)


def test_reprocess_repairs_wrapped_label_without_replacing_concept() -> None:
    """Preserve existing concept IDs and progress when a source word wrap is repaired."""
    headers, course_id = create_course()
    key = f"processed/wrapped-{uuid4().hex}.txt"
    fragment = b"[[PAGE 4]]\nUNIT II\nDifferentiation: "
    storage.put_bytes(key, fragment + b"com- posite functions", content_type="text/plain")
    with SessionLocal() as db:
        source = Resource(
            course_id=course_id, title="wrapped-syllabus.pdf", kind="syllabus_pdf",
            processed_key=key, processing_status="processed",
        )
        db.add(source)
        db.commit()
        source_id = source.id
    url = f"/api/v1/syllabus/sources/{source_id}/generate-map"
    assert client.post(url, headers=headers).status_code == 200
    with SessionLocal() as db:
        old = db.scalar(select(Concept).where(Concept.course_id == course_id, Concept.name == "com- posite functions"))
        assert old is not None
        concept_id = old.id
        old.status = "completed"
        db.commit()
    storage.put_bytes(key, fragment + b"com-\nposite functions", content_type="text/plain")
    response = client.post(url, headers=headers)
    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        concepts = db.scalars(select(Concept).where(Concept.course_id == course_id)).all()
        assert len(concepts) == 2
        repaired = db.get(Concept, concept_id)
        assert repaired is not None
        assert (repaired.name, repaired.status, repaired.source_page) == ("composite functions", "completed", 4)
