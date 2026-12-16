# Architecture Overview

**Handoff reference · Version 1.1 · 2026-12-16**

Intelligent Learning Roadmap is an RVCE-focused modular monolith. A React application calls the FastAPI service. The API owns authorization and coordinates persistence, document processing, concept mapping, and study planning. Compose runs the document worker as a separate process using the same backend code and data services. [Architecture specification](../docs/architecture.md)

```mermaid
flowchart LR
    Learner[Browser] -->|Load learner app| Web[Nginx and React application]
    Learner -->|Authenticated API requests| API[FastAPI]
    API --> DB[(PostgreSQL or local SQLite)]
    API --> Redis[(Redis)]
    API --> Files[(Private document storage)]
    API --> Learning[Python learning logic]
    Worker[Document worker] --> DB
    Worker --> Files
    Worker -->|Optional selective OCR| OCR[Tesseract]
```

| Component | Responsibility | Entry point |
|---|---|---|
| Learner client | Subject onboarding, syllabus review, concept maps, roadmaps, and question frequency | [Frontend source](../frontend/src/) |
| API and services | Authentication, ownership, validation, review transitions, and application orchestration | [API routes](../backend/app/api/v1/) and [services](../backend/app/services/) |
| Persistence | Durable academic and learner data, document-processing state, and audit events | [SQLAlchemy models](../backend/app/models/) and [Alembic migrations](../backend/migrations/) |
| Learning logic | Deterministic PDF interpretation, topic matching, prerequisite ordering, and scheduling | [Python learning package](../ml/) |
| Native scoring | Optional C++ ranking boundary with a Python fallback | [Scoring integration](../backend/app/integrations/scoring_client.py) and [C++ engine](../scoring-engine/) |
| Deployment | API, worker, frontend, PostgreSQL, and Redis services | [Compose configuration](../docker-compose.yaml) |

## Trust and storage boundaries

- The API checks authenticated identity and ownership before reading or modifying restricted records or streaming a retained PDF. Uploaded papers and syllabi stay in private local or S3-compatible storage. [Security specification](../docs/security.md)
- PostgreSQL stores durable state in Compose. SQLite supports local development. Redis supports cache and distributed rate limiting. During Redis loss the service reports degraded readiness and falls back to per-process enforcement. [Operations runbook](../docs/operations.md)
- An RVCE academic owner approves catalog publication. A learner can review the academic evidence in their own workspace, and the application uses that review status to determine which evidence is eligible for mapping, frequency, and planning. [Academic review protocol](../docs/academic-review-protocol.md)

Retained question papers own their optional `exam_paper_scopes` records. These records filter the archive and verified evidence within a course. They cannot enroll a learner or grant another account access. The concept matcher uses versioned, local lexical rules. The study planner consumes reviewed concepts and accepted dependency edges. [Data model](../docs/database-design.md) · [Scheduling](../docs/course-roadmaps.md)

See [SYSTEM-DESIGN.md](SYSTEM-DESIGN.md) for data flow, review transitions, and failure behavior.
