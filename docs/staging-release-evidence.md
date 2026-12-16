# Staging and Release Evidence Record

**Document ID:** ILR-OPS-003  
**Version:** 1.4
**Status:** Candidate-specific template; requires an accountable owner  
**Last reviewed:** 2026-12-16

## 1. How to use this record

The fields below are reserved for an authorized release candidate. Section 6 records an independent local rehearsal.

Copy this file into the approved private release-evidence store for a named candidate. Do not complete it in the repository with production credentials, personal data, private source documents, backup files, or security-sensitive findings. Every `Pending` item must have an evidence link, an accepted residual risk, or a named owner and due date before the release owner makes a decision.

Repository automation is evidence of available controls, not evidence that a particular deployment is safe or approved. Record exact workflow run URLs, artifact identifiers, target revision, environment identity, timestamps, and accountable reviewer names.

## 2. Candidate identity

| Field | Value |
|---|---|
| Candidate revision/tag | `Pending` |
| Staging environment identity and region | `Pending` |
| Deployment timestamp and operator | `Pending` |
| Database migration revision before/after | `Pending` |
| Backend/worker/OCR/frontend/service image digests | `Pending` |
| Configuration and secret-management reference (no secret values) | `Pending` |
| Scope of authorized RVCE sources and test data | `Pending` |

## 3. Operational acceptance matrix

| Gate | Minimum evidence | Accountable owner | Status / artifact link / decision |
|---|---|---|---|
| Deployment and migrations | Controlled deployment log; `alembic current`; health/readiness response; rollback revision | Operations owner | `Pending` |
| Worker and document lifecycle | Submitted bounded test document; worker queue summary; retry/failure/dead-letter observation; storage cleanup result | Operations owner | `Pending` |
| OCR path | OCR image identity and runtime version; Release gates mixed-document API and worker smoke result; staging image-only or mixed permitted PDF; failure behavior, page/text bounds, and private-storage access check | Operations owner and security reviewer | `Pending` |
| Monitoring and alerts | Protected metrics endpoint check; dashboard/scrape identity; readiness/5xx/worker/backup alert test; alert recipient and response time | Operations owner | `Pending` |
| Load and SLO baseline | Revision-specific `scripts/load_test.py` parameters/results; latency/error observations; SLO disposition | Operations owner | `Pending` |
| Backup and restore | Checksum/sidecar artifact; fresh-target restore; sentinel/data verification; measured RPO/RTO; encryption/retention location | Operations owner | `Pending` |
| DAST | `dast.yml` or controlled ZAP report; target scope; finding disposition; retest | Security assessor | `Pending` |
| Dependencies, images, and SBOM | `security-scan.yml` run; dependency audit; standard-backend/frontend image scan and SBOM; OCR-image scan/SBOM when OCR is enabled; retained base/service/DAST pin review; high/critical finding disposition | Security owner | `Pending` |
| Authentication and access control | Student/instructor/admin positive and negative tests; cross-owner resource, question, roadmap, catalog, and admin-access checks; audit-log confirmation | Security assessor and product owner | `Pending` |
| Privacy and data controls | Approved PIA/lawful-basis/retention record; export/deletion exercise; backup/object-storage retention condition | Privacy or data owner | `Pending` |
| Accessibility and learner workflow | Automated workflow artifacts plus keyboard, screen-reader, responsive, subject/syllabus/map/roadmap/question-frequency acceptance | Accessibility reviewer and product owner | `Pending` |
| Academic quality | Approved corpus/source authorization; completed review packet; metrics report; reviewer decision | RVCE academic and learning-quality reviewers | `Pending` |

## 4. Required execution references

Use the controls below as inputs, then retain their candidate-specific output rather than only citing the repository file.

| Control | Purpose |
|---|---|
| `.github/workflows/release-gates.yml` | Python quality, migration lifecycle, frontend, native, Compose/readiness/load, and independent checksum/archive/sentinel restore gate |
| `.github/workflows/backend-tests.yml` | PostgreSQL/Redis integration and backend/ML quality checks |
| `.github/workflows/security-scan.yml` | Dependency audit, container scan, and SBOM artifacts |
| `.github/workflows/dast.yml` | Scheduled/manual OWASP ZAP baseline report |
| `.github/workflows/backup-restore.yml` | Scheduled/manual guarded logical backup and fresh-database restore drill |
| `.github/workflows/frontend-a11y-performance.yml` | Browser accessibility and Lighthouse/bundle evidence |
| `scripts/check_release_environment.py` | Local prerequisite record before attempting equivalent gates |
| `scripts/load_test.py` | Bounded readiness/load measurement input |
| `scripts/export_rvce_review_packet.py` and `scripts/export_academic_review_packet.py` | Private source-linked academic-review packet inputs |

## 5. Exit criteria and exceptions

The release owner may approve only when every matrix row has passing evidence or an explicitly accepted residual risk with severity, rationale, owner, expiry/review date, and mitigation plan. A missing Docker runtime, missing source authorization, unavailable OCR evidence, synthetic-only metric, green build without retained artifacts, or unchecked human review is not a passing gate.

If a gate fails, preserve the relevant non-sensitive logs/reports, record the candidate revision and impact, assign remediation, rerun the affected gate, and attach the retest evidence. Do not replace a failed result with a narrative status update.

## 6. Local rehearsal on 2026-12-16

This run used the local working tree based on `a39e6bf` with unpublished changes. No hosted checks, external deployment or production database migration were requested. The image manifests below identify the Podman builds used for local checks.

| Image | Local manifest digest |
|---|---|
| Standard API | `sha256:8d15deeb2468d830bf14e55979c944244ff17112bad2bb1de5033bdaae387df4` |
| OCR API and worker | `sha256:0b07b6e52a8b70639eb5f24036cac028e2de9e38b0ba503026ee7664e7b3c63c` |
| Frontend | `sha256:2171b756f2845c521befc295cafb708e7b3c85733851f0290d8a657a7d3066e8` |

The disposable standard API stack shared an isolated network with PostgreSQL, Redis, Nginx and the worker. Migrations from an empty database reached `0019_exam_paper_scopes`. Synthetic syllabus processing, concept review, paper ownership, semester filtering, verified unit counts, roadmap generation, protected metrics and the service integration test passed. A readiness probe with ten workers returned 100 successful responses out of 100 with a 157.91 ms p95. This probes readiness only. It cannot establish latency for document processing or concurrent learner traffic.

The OCR container passed all six document regression cases, including real Tesseract on a mixed PDF. A separate PostgreSQL drill validated the checksum sidecar, preserved the original destination on a failed restore and confirmed the restored row after a successful retry. [Trivy results](security-audit.md#local-recheck-on-2026-12-16) cover all three images. Full JSON reports, image identifiers, SPDX inventories and stack output are retained outside version control in `.venv-verification/local-1216/`.

The [local staging launcher](operations.md#local-staging-with-podman) then started a separate OCR-enabled API and worker, a clean PostgreSQL database, Redis and the frontend. Windows reached the login route and API readiness endpoint through loopback. A 390-pixel Chromium session registered a temporary learner, restored the session, fetched the branch catalog and opened Question frequency. The temporary account was deleted with HTTP 204.

An external staging target, hosted CI run, representative workload measurements, recovery objectives, routed alerts, independent security assessment, privacy review and human accessibility acceptance remain outside this local evidence.
