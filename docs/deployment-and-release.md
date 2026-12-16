# Deployment and Release Specification

**Document ID:** ILR-REL-001
**Version:** 2.14
**Status:** Implementation-complete development baseline
**Last reviewed:** 2026-12-16

## 1. Supported deployment modes

See [local Podman staging](operations.md#local-staging-with-podman) for the loopback-only rehearsal with isolated data and [runtime evidence](staging-release-evidence.md#6-local-rehearsal-on-2026-12-16) for its limits.

| Mode | Intended use | Dependencies |
|---|---|---|
| Local no-service | Development and unit testing | Python, Node.js, SQLite |
| Docker Compose | Integrated development or controlled staging | Docker, PostgreSQL, Redis |
| Production | Requires operational approval | Managed database, secrets, TLS, observability, backup/recovery, object storage, and external security acceptance |

## 2. Release inputs

A release candidate shall identify the source revision, Python and Node versions, dependency lockfiles, container base image digests or versions, database migration state, and configuration template. Runtime secrets must be supplied outside the repository.

For `ENVIRONMENT=production`, provide the same `FRONTEND_ORIGIN` and `METRICS_AUTH_TOKEN` values to the API and document worker. Startup validates both processes before they accept traffic or work: secrets must be distinct/non-placeholder/non-whitespace-padded values of at least 32 characters; the database URL must name a PostgreSQL database using the installed driver; browser origins must be exact HTTPS origins without credentials or URL components; and bootstrap administrator variables must be absent.

Build the frontend with an approved `VITE_API_URL` and the matching origin-only `API_CONNECT_SRC` list. The Nginx image renders `API_CONNECT_SRC` into `connect-src` at runtime; use the API origin(s), not `/api/v1` path values. The controlled release verifier confirms that Compose and the frontend image declare both settings, but it cannot approve the operator-supplied hostnames.

The standard backend image excludes the optional OCR stack. OCR releases must use `backend/Dockerfile.ocr`, which shares the non-root migration entrypoint and targeted Debian TLS and compression package updates with the standard backend image. An OCR release must verify the installed Tesseract/PyMuPDF versions and apply the same migration startup gate before serving.

The **Release gates** workflow builds the OCR image and runs a synthetic mixed-document smoke check with networking disabled and the fixture source mounted read-only. This exercises native Tesseract through the exam API and worker extraction service. Attach the run to the candidate evidence alongside OCR size/error tests and staging private-source access checks.

All controlled container execution paths use a versioned digest reference: the standard and OCR backend use Python `3.12.16-slim-trixie`, the frontend builder uses Node `24.22.1-alpine3.24`, Compose and service-integration tests use PostgreSQL `16.16-alpine3.24` and Redis `7.4.12-alpine3.22`, and DAST uses ZAP `2.17.0`. `scripts/verify_release.py` rejects a missing or changed required reference. A digest refresh is a security-sensitive change: record the upstream reference, rerun image scans/SBOM generation and runtime checks, and attach the results to the candidate evidence record.

## 3. Release gates

The following checks are required before a release is approved:

1. Backend tests, lint, type checks, and dependency audit pass.
2. Frontend lockfile installation and production build pass.
3. C++ tests pass using the supported compiler/toolchain.
4. Database migrations apply cleanly to an empty database and have a tested rollback or documented recovery procedure. The backend and release workflows exercise SQLite through head. Revision `0019_exam_paper_scopes` adds optional retained-paper attributions. Back them up before downgrading. At `0018_private_object_cleanup`, drain outstanding private-file deletions before downgrade. The `0017` guard also requires all question years to be known before downgrade to `0016`. The PostgreSQL integration and Compose workflows verify application and service startup.
5. API authentication, ownership, upload validation, and rate limiting are tested.
6. Container images are scanned and an SBOM is produced by the security workflow.
7. Secrets, demo accounts, default credentials, and development fallbacks are removed or overridden.
8. A rollback revision, checksum-verified backup/restore drill, database recovery plan, DAST report, and audit-retention policy are recorded.
9. `python scripts/verify_release.py` passes, including controlled-document identity/uniqueness, configuration, migration-gate, GitHub Action pin, and controlled container-image pin checks.

## 6. Automated acceptance workflows

- `backend-tests.yml` runs backend/ML quality checks and PostgreSQL/Redis integration checks.
- `frontend-checks.yml` runs the locked frontend build, browser smoke tests, and dependency audit.
- `frontend-a11y-performance.yml` runs Playwright accessibility checks, the bundle budget, and Lighthouse accessibility/performance thresholds.
- `security-scan.yml` runs the Python audit, npm lockfile audit, and standard backend, OCR backend, and frontend image scans independently. It retains the full HIGH/CRITICAL findings and SPDX 2.3 inventories for each built image. The aggregate `dependency-and-container-scan` check requires both audits and all image gates to pass. The image gate fails on HIGH or CRITICAL findings with an available fix. Release owners review the remaining findings using the full reports.
- `compose-smoke.yml` starts the integrated stack, requires full readiness, and runs the synthetic learner flow through the standalone worker, syllabus review, the private paper archive, question frequency, the roadmap, and protected metrics.
- `dast.yml` runs the scheduled/manual OWASP ZAP baseline scan and retains the report artifact.
- `backup-restore.yml` performs a scheduled/manual PostgreSQL logical backup with a SHA-256 sidecar and restores it into a fresh database through the same guarded script.
- `release-gates.yml` verifies repository release invariants and builds the locked frontend for tagged/manual release candidates. It runs the same integrated smoke check and 100 readiness probes that require healthy Redis and PostgreSQL. Its backup drill checks a SHA-256 dump, validates archive readability, restores into a fresh target with fail-fast/no-owner options, and verifies a sentinel row.

## 4. Deployment procedure

1. Build immutable images from the approved revision.
2. Scan images and dependencies.
3. Provision secrets and private network connectivity.
4. Apply database migrations using a controlled deployment identity. Compose performs this as a startup gate for the integrated stack; production orchestration should use an equivalent one-shot migration job.
5. Deploy backend, worker components if enabled, Redis, and frontend.
6. Run health checks, image verification, and a smoke test against the deployed API.
7. Confirm logs, metrics, rate limiting, backup jobs, backup checksum artifacts, and a restore drill into an explicitly named fresh target.
8. Record the release revision and verification evidence.

## 5. Rollback

Application rollback must use the previous approved image. Database rollback must follow the migration-specific recovery plan; destructive schema reversions must not be attempted without a checksum-verified backup and an explicitly recorded target. If a security issue is involved, revoke affected secrets and tokens as part of the rollback response.
