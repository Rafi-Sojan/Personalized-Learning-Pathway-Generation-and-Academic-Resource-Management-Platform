"""Read-after-write checks for learner concept lists and cached course progress."""

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models import Concept, SyllabusVersion
from scripts.smoke_stack import register_learner


client = TestClient(app)


@pytest.fixture
def course_concepts():
    """Create two syllabus-backed nodes for a fresh learner."""
    headers = register_learner(client)
    response = client.post("/api/v1/courses", headers=headers, json={"code": "ALG1", "title": "Algebra"})
    assert response.status_code == 201
    course_id = response.json()["id"]
    with SessionLocal() as db:
        version = SyllabusVersion(course_id=course_id, label="Algebra syllabus")
        db.add(version)
        db.flush()
        nodes = [Concept(course_id=course_id, syllabus_version_id=version.id, name=name) for name in ("Sets", "Groups")]
        db.add_all(nodes)
        db.commit()
        return headers, course_id, nodes[0].id, nodes[1].id


def test_prerequisite_review_refreshes_all_concept_views(course_concepts):
    """Accepted, proposed and rejected edges agree across every cached list and detail."""
    headers, course_id, parent, child = course_concepts
    path = f"/api/v1/concepts/{child}/prerequisites"

    def check_views(accepted, suggested):
        """Read the same concept in detail and in each list scope."""
        detail = client.get(f"/api/v1/concepts/{child}", headers=headers).json()
        views = [detail]
        for scope in ({}, {"course_id": course_id}):
            for syllabus_only in (False, True):
                rows = client.get("/api/v1/concepts", headers=headers, params={**scope, "syllabus_only": syllabus_only}).json()
                views.append(next(row for row in rows if row["id"] == child))
        assert all(row["prerequisites"] == accepted and row["suggested_prerequisites"] == suggested for row in views)

    check_views([], [])
    assert client.post(path, headers=headers, json={"prerequisite_id": parent}).status_code == 201
    check_views([parent], [])
    for status, expected in (("proposed", [parent]), ("rejected", [])):
        assert client.post(f"{path}/{parent}/review", headers=headers, params={"status": status}).status_code == 200
        check_views([], expected)


@pytest.mark.parametrize("method", ["progress", "quiz"])
def test_completion_refreshes_cached_course_and_concept(course_concepts, method):
    """Completing a topic is immediately visible in both learner summaries."""
    headers, course_id, concept_id, _ = course_concepts

    def read_progress():
        """Read course completion and the corresponding concept's current status."""
        course, = client.get("/api/v1/courses", headers=headers).json()
        rows = client.get("/api/v1/concepts", headers=headers, params={"course_id": course_id}).json()
        return course["progress"], next(row["status"] for row in rows if row["id"] == concept_id)

    assert read_progress() == (0, "not_started")
    if method == "progress":
        assert client.post("/api/v1/progress", headers=headers, json={"concept_id": concept_id, "completed": True}).status_code == 200
    else:
        assert client.post(f"/api/v1/quizzes/{concept_id}/attempts", headers=headers, json={"answer_index": 0}).status_code == 201
    assert read_progress() == (50, "completed")
