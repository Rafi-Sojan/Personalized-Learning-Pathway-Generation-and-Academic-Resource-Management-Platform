# System Design

**Handoff reference · Version 1.2 · 2026-12-16**

## Subject and syllabus flow

1. A learner enrolls in a verified catalog subject or creates a private workspace using a supported branch, scheme, and semester. Private workspaces and published RVCE course identities have distinct provenance.
2. An authenticated owner uploads a syllabus PDF. The API validates the upload, stores it privately with a checksum, and records processing state. In worker mode, the document worker claims durable queued work, checks the checksum, and extracts bounded page-tagged text. The optional OCR runtime handles supported image pages.
3. Map generation creates versioned pending syllabus records with unit, topic hierarchy, physical page, and source references. It also extracts a separate workload profile. After review, verified topics from the current version are eligible for evidence-based mapping and new roadmaps. An available workload profile requires verification before it controls a persisted plan. [Ingestion specification](../docs/syllabus-and-paper-ingestion.md)

## Historical questions and frequency

1. The paper importer parses digital text, positional layout, and optional selective OCR within the configured limits. It records printed Part, number, subpart, page, and marks when available. Part A is quiz material and Part B is main-question material when established by the source or uploader.
2. The v5 matcher proposes verified current-syllabus topics and records ranked evidence. It abstains when the evidence is weak, the margin is too small, or distinct competing exact topics are present. Imported rows begin in `pending_review`. Reviewers can correct fields and transcribe a missing printed row against its retained source. Migration `0015_exam_source_identity` preserves the original import fingerprint during corrections.
3. Frequency and repeated wording apply the same syllabus unit, year, text, topic, assessment, and format filters as the archive. Verified mapped main questions contribute to topic counts. Repeated wording uses verified main rows with the same normalized prompt. Both views carry the retained PDF identity and page. Pending and rejected rows contribute zero frequency evidence. [Evaluation record](../docs/evaluation.md) [API specification](../docs/api-specification.md)

4. Revision `0019` records one evidence page for each branch, scheme and semester attributed to a retained PDF. Filters require one matching tuple. Several matching tuples never multiply a question. The account export includes these rows and deleting a resource removes them.

## Roadmap rules

See [roadmap feasibility](../docs/course-roadmaps.md) for dependency layers, minimum activity durations and capacity calculations.

- Course plans use one owned subject. Semester plans use explicitly selected owned subjects in the same program, scheme, and semester.
- Printed unit order and accepted prerequisites constrain scheduling. Reviewed historical evidence and learner mastery can change priority within the eligible unit. Verified CIE-only scope excludes those units from SEE coverage and revision.
- The scheduler checks capacity before persistence and emits typed sessions. Completion can update mastery, which informs a subsequent plan. [Roadmap API contract](../docs/api-specification.md#42-roadmap-generation-contract)

## Failure and recovery behavior

| Condition | Behavior |
|---|---|
| Extraction exceeds a bound or OCR fails | The operation surfaces an error. Paper import validates extraction before storing the source and rows. |
| A paper import adds no new rows or persistence fails | The transaction rolls back and the uncommitted private object is removed. |
| A paper copy preserves the same serialized PDF pages | The course-scoped paper identity rejects the duplicate with HTTP `409`. |
| A document-processing attempt fails or its lease expires | Durable state records a retryable or terminal failure according to the configured attempt limit. |
| Account deletion encounters a storage outage | The account transaction retains private object keys for a bounded worker retry. A successful deletion removes its pending job. |
| A persistent database needs schema changes | Use the Alembic history and a verified backup for the intended database. The current repository head is `0019_exam_paper_scopes`. |

[Document processing service](../backend/app/services/document_processing.py) [Database design](../docs/database-design.md) [Operations runbook](../docs/operations.md)
