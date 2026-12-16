"""Check paper-level provenance and the consistency of verified frequency counts."""

from fastapi.testclient import TestClient

from app.main import app
from app.db.session import SessionLocal
from app.models import ExamPaperScope
from scripts.smoke_stack import check_syllabus, fixture_pdf, register_learner


def test_shared_paper_scopes_and_verified_frequency() -> None:
    """One paper can serve multiple branches without duplicating evidence or leaking it."""
    client = TestClient(app)
    owner, other = register_learner(client), register_learner(client)
    course = client.post("/api/v1/courses", headers=owner, json={"code": "TREES", "title": "Tree algorithms"})
    query = {"course_id": course.json()["id"]}
    concept = check_syllabus(client, owner, query["course_id"], 5)
    api = "/api/v1/exams"
    pdf = fixture_pdf("PART B", "1. Explain binary search trees. (10 marks)", "2. Describe binary tree traversals.")
    upload = client.post(f"{api}/import-pdf", headers=owner, params=query, data={"source": "Shared CIE", "assessment_type": "test"},
                         files={"file": ("shared.pdf", pdf, "application/pdf")})
    assert upload.status_code == 201, upload.text
    first, second = upload.json()
    scopes = f"{api}/papers/{first['source_resource_id']}/scopes"
    scope = {"program_code": "cse", "scheme_year": 2022, "semester": 3, "source_page": 1}
    assert client.post(scopes, headers=other, json=scope).status_code == 404
    assert client.get(f"{api}/questions", params={**query, "semester": 3}, headers=owner).json() == []
    for invalid in ({"source_page": 2}, {"semester": 0}, {"program_code": "ZZ"}, {"scheme_year": 2024}):
        assert client.post(scopes, headers=owner, json={**scope, **invalid}).status_code == 422
    for branch, semester in (("cse", 3), ("CS", 3), ("EC", 4)):
        response = client.post(scopes, headers=owner, json={**scope, "program_code": branch, "semester": semester})
        assert response.status_code == 200, response.text
    paper, = client.get(f"{api}/papers", headers=owner, params=query).json()
    assert len(paper["scopes"]) == 2
    assert paper["scopes"][0] == {**scope, "program_code": "CS"}
    assert client.get(f"{api}/frequency", headers=owner, params=query).json()["question_count"] == 0
    for row in (first, second):
        review = client.post(f"{api}/questions/{row['id']}/review", headers=owner,
                             params={"status": "verified", "concept_id": concept})
        assert review.status_code == 200, review.text
    for filters, count in (({"scheme_year": 2022}, 2), ({"program_code": "CSE", "semester": 4}, 0),
                           ({"program_code": "CS", "unit_label": "I"}, 2), ({"semester": 4, "search": "traversals"}, 1)):
        params = {**query, **filters}
        questions = client.get(f"{api}/questions", params=params, headers=owner).json()
        report = client.get(f"{api}/frequency", params=params, headers=owner).json()
        assert report["question_count"] == len(questions) == count
        if count == 2:
            assert report["units"] == [{"unit_label": "I", "question_count": 2, "total_marks": 10,
                                         "retained_pdf_count": 1, "missing_marks_count": 1}]
            assert report["topics"][0]["retained_pdf_count"] == 1
    assert client.delete(f"{scopes}/CS/2022/3", headers=other).status_code == 404
    assert client.delete(f"{scopes}/CS/2022/3", headers=owner).status_code == 204
    assert client.get(f"{api}/questions", headers=owner, params={**query, "program_code": "CS"}).json() == []
    assert len(client.get(f"{api}/questions", headers=owner, params=query).json()) == 2
    archive = client.get("/api/v1/auth/export", headers=owner).json()
    assert archive["exam_paper_scopes"] == [
        {**scope, "resource_id": first["source_resource_id"], "program_code": "EC", "semester": 4},
    ]
    assert client.get("/api/v1/auth/export", headers=other).json()["exam_paper_scopes"] == []
    assert client.post("/api/v1/auth/delete", headers=owner, json={"confirm_email": archive["user"]["email"]}).status_code == 204
    with SessionLocal() as db:
        assert db.get(ExamPaperScope, (first["source_resource_id"], "EC", 2022, 4)) is None
