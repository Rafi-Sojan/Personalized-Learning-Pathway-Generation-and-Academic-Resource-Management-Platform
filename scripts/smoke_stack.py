"""Check learner and worker behavior against a disposable running Compose stack."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from io import BytesIO
import os
import secrets
import time

import httpx2
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


def require(condition: bool, message: str) -> None:
    """Fail a smoke check with a short message that excludes credentials and document contents."""
    if not condition:
        raise RuntimeError(message)


def expect(response: httpx2.Response, status: int) -> httpx2.Response:
    """Check one response without disclosing request headers or returned tokens."""
    require(
        response.status_code == status,
        f"{response.request.method} {response.request.url.path}: expected {status}, got {response.status_code}",
    )
    return response


def fixture_pdf(*lines: str) -> bytes:
    """Create one synthetic, selectable-text page using the installed PDF library."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=595, height=842)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
    safe_lines = [line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for line in lines]
    text = "\n".join(f"({line}) Tj T*" for line in safe_lines)
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 12 Tf 16 TL 72 760 Td\n{text}\nET".encode("ascii"))
    page.replace_contents(content)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def wait_for_ready(client: httpx2.Client, frontend: str, timeout: int) -> None:
    """Wait for PostgreSQL and Redis readiness together with the frontend health response."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            readiness = client.get("/health/ready")
            ui = client.get(f"{frontend}/health")
            if readiness.status_code == 200 and readiness.json()["status"] == "ready" and ui.status_code == 200:
                return
        except (httpx2.TransportError, ValueError, KeyError):
            pass
        time.sleep(1)
    raise RuntimeError("API did not reach full readiness with Redis and a healthy frontend")


def register_learner(client: httpx2.Client) -> dict[str, str]:
    """Register a disposable student and keep the bearer token in memory."""
    learner = expect(client.post("/api/v1/auth/register", json={
        "email": f"stack-{secrets.token_hex(6)}@example.com",
        "name": "Compose smoke learner",
        "password": secrets.token_urlsafe(24),
    }), 201).json()
    return {"Authorization": f"Bearer {learner['access_token']}"}


def check_syllabus(client: httpx2.Client, owner: dict[str, str], course_id: str, timeout: int) -> str:
    """Queue the syllabus, wait for worker output, and verify its source-linked concept."""
    source = fixture_pdf("UNIT I - 02 Hrs.", "Binary Search Trees")
    upload = expect(client.post(
        "/api/v1/syllabus/sources/upload", headers=owner, params={"course_id": course_id},
        files={"file": ("smoke-syllabus.pdf", source, "application/pdf")},
    ), 201).json()
    resource_id = upload["id"]
    source_path = f"/api/v1/syllabus/sources/{resource_id}"
    queued = expect(client.post(f"{source_path}/process", headers=owner), 200).json()
    require(queued["processing_status"] in {"queued", "processing", "processed"}, "Syllabus processing did not queue")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        records = expect(client.get("/api/v1/syllabus/sources", headers=owner, params={"course_id": course_id}), 200).json()
        result = next(row for row in records if row["id"] == resource_id)
        if result["processing_status"] == "processed":
            require(result["processing_attempts"] == 1, "Expected one syllabus processing attempt")
            break
        require(result["processing_status"] not in {"failed", "retryable"}, "Worker could not process the synthetic syllabus")
        time.sleep(1)
    else:
        raise RuntimeError("Worker did not process the synthetic syllabus within the timeout")
    expect(client.post(f"{source_path}/generate-map", headers=owner), 200)
    records = expect(client.get("/api/v1/syllabus/records", headers=owner, params={"course_id": course_id}), 200).json()
    topic = next((row for row in records if row["mapped_concept_id"] and row["source_text"] == "Binary Search Trees"), None)
    require(bool(topic and topic["source_page"] == 1 and topic["unit_label"] == "I"), "Concept map lost its source page or unit")
    expect(client.post(
        f"/api/v1/syllabus/records/{topic['id']}/review", headers=owner, params={"status": "verified"},
    ), 200)
    profile = expect(client.get("/api/v1/syllabus/profile", headers=owner, params={"course_id": course_id}), 200).json()
    if profile["available"]:
        expect(client.post(
            f"/api/v1/syllabus/profile/{profile['syllabus_version_id']}/review", headers=owner, json={"status": "verified"},
        ), 200)
    return topic["mapped_concept_id"]


def check_paper(client: httpx2.Client, owner: dict[str, str], other: dict[str, str], course_id: str, concept_id: str) -> None:
    """Check private source access and verify that review controls question frequency."""
    paper = fixture_pdf("CIE 1 Question Paper", "CS, 2022 Scheme, Semester 3", "PART B", "1. Explain binary search trees. (5 marks)")
    rows = expect(client.post(
        "/api/v1/exams/import-pdf", headers=owner, params={"course_id": course_id},
        files={"file": ("smoke-paper.pdf", paper, "application/pdf")},
        data={"source": "Smoke fixture", "exam_year": str(date.today().year), "assessment_type": "test"},
    ), 201).json()
    require(len(rows) == 1 and rows[0]["source_page"] == 1 and rows[0]["marks"] == 5, "Paper row lost its page or printed mark")
    question = rows[0]
    source = f"/api/v1/exams/papers/{question['source_resource_id']}"
    require(expect(client.get(source, headers=owner), 200).content == paper, "Source PDF differs from the original upload")
    expect(client.get(source, headers=other), 404)
    frequency = "/api/v1/exams/frequency"
    params = {"course_id": course_id, "program_code": "CS", "scheme_year": 2022, "semester": 3}
    scope = {"program_code": "CS", "scheme_year": 2022, "semester": 3, "source_page": 1}
    expect(client.post(f"{source}/scopes", headers=other, json=scope), 404)
    expect(client.post(f"{source}/scopes", headers=owner, json=scope), 200)
    before = expect(client.get(frequency, headers=owner, params=params), 200).json()
    require(before["question_count"] == 0, "Unreviewed paper row entered frequency counts")
    expect(client.post(
        f"/api/v1/exams/questions/{question['id']}/review", headers=owner,
        params={"status": "verified", "concept_id": concept_id},
    ), 200)
    after = expect(client.get(frequency, headers=owner, params=params), 200).json()
    require(after["units"] == [{"unit_label": "I", "question_count": 1, "retained_pdf_count": 1,
                                "missing_marks_count": 0, "total_marks": 5}], "Incorrect scoped unit totals")
    excluded = expect(client.get(frequency, headers=owner, params={**params, "semester": 4}), 200).json()
    require(excluded["question_count"] == 0, "A paper was attributed to an unrelated semester")
    require(after["mapped_main_question_count"] == 1 and after["topics"][0]["total_marks"] == 5, "Verified frequency lost source evidence")
    expect(client.get(frequency, headers=other, params=params), 404)


def main() -> int:
    """Run the integrated check and report only verified milestones."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--frontend", default="http://frontend:5173")
    parser.add_argument("--browser-origin", default="http://localhost:5173")
    parser.add_argument("--browser-api-origin", default="http://localhost:8000")
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    token = os.environ.get("METRICS_AUTH_TOKEN")
    if not token or args.timeout < 1:
        parser.error("METRICS_AUTH_TOKEN and a positive timeout are required")
    try:
        with httpx2.Client(base_url=args.api, timeout=8, trust_env=False) as client:
            wait_for_ready(client, args.frontend, args.timeout)
            ui = expect(client.get(f"{args.frontend}/login"), 200)
            directives = ui.headers.get("content-security-policy", "").split(";")
            connect = next((directive.split()[1:] for directive in directives if directive.strip().startswith("connect-src ")), [])
            require(args.browser_api_origin in connect and "id=\"root\"" in ui.text, "Frontend entry point or API CSP origin missing")
            cors = expect(client.options("/api/v1/courses", headers={
                "Origin": args.browser_origin, "Access-Control-Request-Method": "GET",
            }), 200)
            require(cors.headers.get("access-control-allow-origin") == args.browser_origin, "Browser origin missing from API CORS")
            expect(client.get("/metrics"), 401)
            owner, other = register_learner(client), register_learner(client)
            expect(client.get("/api/v1/admin/processing", headers=owner), 403)
            course = expect(client.post("/api/v1/courses", headers=owner, json={
                "code": "SM101", "title": "Stack smoke subject", "description": "",
            }), 201).json()
            course_id = course["id"]
            concept = check_syllabus(client, owner, course_id, args.timeout)
            check_paper(client, owner, other, course_id, concept)
            plan = expect(client.post("/api/v1/roadmap/generate", headers=owner, json={
                "course_id": course_id, "target_date": (date.today() + timedelta(days=14)).isoformat(), "daily_minutes": 60,
            }), 201).json()
            require(bool(plan["items"]), "Generated roadmap is empty")
            metrics = expect(client.get("/metrics", headers={"Authorization": f"Bearer {token}"}), 200).text
            require(any(
                line.startswith('roadmap_document_resources{state="processed"} ') and int(line.split()[-1]) >= 1
                for line in metrics.splitlines()
            ), "Authorized metrics scrape did not see the processed document")
    except (RuntimeError, httpx2.HTTPError, KeyError, StopIteration, ValueError) as exc:
        parser.exit(1, f"Stack smoke failed: {exc}\n")
    print("Stack smoke passed: readiness, browser origins, worker processing, source ownership, verified frequency, roadmap, and protected metrics.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
