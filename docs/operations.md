# Operations and Runbook

**Document ID:** ILR-OPS-001
**Version:** 3.6
**Status:** Implementation-complete development baseline
**Last reviewed:** 2026-12-16

## 1. Operational responsibility

The operator is responsible for configuration, secret provisioning, migrations, health verification, log review, backup verification, and incident escalation. This runbook supports development and controlled staging; it is not a substitute for a production service-level agreement.

## Local staging with Podman

Run [the isolated staging launcher](../deployment/local-staging.sh) from the repository root in a Linux or WSL session with rootless Podman, slirp4netns, OpenSSL and curl. Prepare the pinned PostgreSQL and Redis images from `docker-compose.yaml`, the local pause image and both application images first. The command below uses the default frontend API origin.

```bash
podman build -f backend/Dockerfile.ocr -t localhost/ilr-staging-api .
podman build -f frontend/Dockerfile -t localhost/ilr-staging-ui frontend
STAGING_BACKEND_IMAGE=localhost/ilr-staging-api \
STAGING_FRONTEND_IMAGE=localhost/ilr-staging-ui \
bash deployment/local-staging.sh
```

The launcher requires free loopback ports 5173 and 8000 and refuses to replace an existing pod or file volume. It uses a separate PostgreSQL database, Redis instance and upload volume. Credentials are generated for this pod. Only the web client and API are published on loopback. The OCR image serves both API and worker. No existing learner data or catalog approvals are imported. Visit [the staging application](http://localhost:5173) and create a disposable learner account. Inspect `podman pod ps` and `podman ps --pod` if readiness fails. Use `podman pod stop ilr-local-staging` to stop the deployment while retaining its data. These local HTTP settings are unsuitable for public access.

## Local no-service development

The API can run with SQLite and the process-local rate-limit fallback:

```bash
python scripts/check_environment.py
python scripts/check_release_environment.py
python -m venv .venv
# Windows PowerShell
.venv\\Scripts\\Activate.ps1
python -m pip install -r backend/requirements.txt -r ml/requirements.txt
alembic -c backend/alembic.ini upgrade head
# PowerShell: $env:PYTHONPATH = "$PWD;$PWD\backend"
# macOS/Linux: export PYTHONPATH=".:./backend"
uvicorn app.main:app --reload --app-dir backend
```

Start the frontend separately:

```bash
cd frontend
npm ci
npm run dev
```

Create a learner from the login screen, or configure `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD` to bootstrap a local administrator. Fresh local startup does not create sample courses or user accounts.

## Full Compose stack

```bash
docker compose up --build
```

Services:

| Service | Purpose | Local address |
|---|---|---|
| `frontend` | Vite development UI | `http://localhost:5173` |
| `backend` | FastAPI API | `http://localhost:8000` |
| `worker` | Queued PDF processing worker | internal |
| `postgres` | Persistent relational database | `localhost:5432` |
| `redis` | Rate-limit/cache service | `localhost:6379` |

The database and Redis volumes are named `postgres_data` and `redis_data`. Uploads and processed text are mounted from the repository `storage/` directory. The backend applies Alembic migrations before serving, and the worker waits for backend readiness before consuming documents. Both services receive the browser-origin and metrics-token settings required by production startup validation. A document is retried up to `DOCUMENT_MAX_PROCESSING_ATTEMPTS`, with `DOCUMENT_RETRY_DELAY_SECONDS` between attempts; terminal failures remain visible as `failed` for operator review. An extracted-text limit failure is a deliberate fail-closed processing error: increase the reviewed limit or use a smaller source, then retry; do not use a partial processed file. OCR dependencies in `backend/requirements-ocr.txt` are optional; build `backend/Dockerfile.ocr` from the repository root when an OCR-enabled image is required. Its image shares the normal migration entrypoint and non-root runtime; release evidence must include its scan and SBOM as well as OCR-specific functional checks. Compose uses versioned digest-pinned PostgreSQL and Redis images; do not replace them with floating tags locally or in a deployment override without completing the controlled pin-refresh review. While Redis is healthy, login and expensive-operation limits use stable shared namespaces so every API process consumes the same quota key for a client. If Redis is temporarily unavailable, the cache and rate-limit clients use bounded process-local fallback values that honor their configured expiries; a later successful remote write, increment, or delete clears any stale fallback copy. The fallback is not distributed, so production monitoring must treat `ready-with-redis-fallback` as a degraded state and restore Redis before relying on multi-instance cache or rate-limit consistency.

Compose defaults to `DOCUMENT_PROCESSING_MODE=worker`. Processing requests queue the source and return its current state for polling. The standalone worker claims queued jobs from PostgreSQL. Repeat requests preserve queued jobs and active leases. For a standalone API without a worker, the default `background` mode starts the same processing function after responding.

## Configuration

Copy `.env.example` to `.env` for local overrides. Important values include:

- `DATABASE_URL`
- `REDIS_URL`
- `SECRET_KEY`
- `ACCESS_TOKEN_EXPIRE_MINUTES`
- `FRONTEND_ORIGIN`
- `VITE_API_URL` for the built browser client and origin-only `API_CONNECT_SRC` for its Nginx `connect-src` policy
- `UPLOAD_DIR`
- `PROCESSED_DIR`
- `MAX_UPLOAD_SIZE_MB`
- `MAX_PDF_PAGES` and `MAX_EXTRACTED_TEXT_CHARS` for bounded syllabus and paper processing
- `STORAGE_BACKEND`, `STORAGE_BUCKET`, `STORAGE_PREFIX`, and `STORAGE_ENDPOINT_URL`
- `AUDIT_RETENTION_DAYS`
- `DOCUMENT_MAX_PROCESSING_ATTEMPTS` and `DOCUMENT_RETRY_DELAY_SECONDS`
- `DOCUMENT_WORKER_TIMEOUT_SECONDS` for stale-worker lease recovery
- `METRICS_AUTH_TOKEN` to protect `/metrics` in a private monitoring network
- `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD` for development bootstrap only

Never commit `.env` or real credentials.

When `ENVIRONMENT=production`, startup rejects placeholder, reused, whitespace-padded, or short signing/metrics secrets; URLs outside the installed PostgreSQL driver form or without a named database; SQLite; and browser origins that are wildcarded, HTTP, malformed, or carry credentials/path/query/fragment data. It also rejects development initial-admin variables. Set an explicit PostgreSQL `DATABASE_URL`, one or more exact HTTPS `FRONTEND_ORIGIN` values, and distinct high-entropy `SECRET_KEY`/`METRICS_AUTH_TOKEN` values through the deployment secret manager before starting either the API or worker.

Build the frontend with `VITE_API_URL` ending in its API path (normally `/api/v1`) and supply `API_CONNECT_SRC` as the corresponding space-delimited URL origins only. The Nginx runtime template renders that value into `connect-src`; mismatched values can either break the client or authorize an unintended browser connection. The deployment operator must approve both values and keep them out of learner-controlled configuration.

## Database lifecycle

Development startup creates missing tables automatically. No account or course is seeded by default. Production does not create tables; run the checked-in migration first:

```bash
alembic -c backend/alembic.ini upgrade head
```

The current application requires `0019_exam_paper_scopes`. Before downgrading through `0019`, export or back up the new attributions. Drain private-object deletion work before downgrading through `0018`. Back up an existing database before upgrading and record the prior and resulting Alembic revisions. If undated questions have been stored, keep `0017` or restore the pre-upgrade backup for rollback. The migration refuses to restore a required year while any rows are undated. The `0016` downgrade drops PDF page fingerprints, and the `0015` downgrade drops original question fingerprints. For upgrades that cross `0014`, verify that legacy plans received a start date and each plan item received its concept's course ID. The `0014` downgrade represents a semester plan by its first ordered course.

PostgreSQL remains authoritative. Redis may be flushed or unavailable without destroying progress, quiz, or roadmap records.

Create and restore logical PostgreSQL backups with the repository scripts:

```bash
python scripts/backup_database.py
python scripts/restore_database.py backups/learning-<timestamp>.dump
```

The backup command exclusively reserves a same-directory `.partial` file with owner-only permissions on POSIX. It uses hard links to publish the completed dump and UTF-8 checksum record without overwriting existing files. Choose a destination filesystem that supports hard links. If the command reports a failure, it removes its own partial files and any dump it published without a matching sidecar. An interrupted process may leave a partial file. Check for an active writer before recovering it.

Specify the PostgreSQL host, port, and database in the URI authority and path. The utilities reject query options that can redirect the connection. Passwords in the authority or the `password` query option are passed through the child environment. Restore checks the checksum and archive structure, then asks for the decoded database name. It applies `--clean`, `--if-exists`, `--no-owner`, and `--no-privileges` in a single transaction. A successful restore replaces objects from the archive. A database error rolls the transaction back.

Do not use `--allow-unverified` except after an operator has independently verified a legacy backup's integrity and recorded that exception. Backup files and sidecars are ignored by Git and must be encrypted and retained according to the production policy.

## Historical paper duplicate review

Run `python scripts/audit_exam_duplicates.py` from the repository root with the intended `DATABASE_URL` and private storage configuration. Pass `--course-id` to limit the report to a subject. The command opens SQLite files read-only and starts a read-only PostgreSQL transaction. It groups raw checksum matches and serialized page matches within each course. For older rows it can read retained source objects to compute the page fingerprint and report missing or invalid evidence. Each candidate group includes the resource IDs and counts of total and verified questions. The report contains archive metadata and belongs in the private review location. A reviewer records which source represents each paper before any corrective action is applied.

## Health verification

`make compose-smoke` builds and starts the configured Compose stack, waits for readiness, and checks the API and frontend. It leaves services running and preserves named volumes. Use `make compose-down` to stop the local stack afterward.

After startup, verify that the API responds, the interactive documentation loads, the frontend can reach the configured API origin, database migrations are current, and Redis connectivity is either healthy or intentionally operating in fallback mode. Perform an authenticated smoke test for learner registration/login, branch/scheme/semester subject creation, optional syllabus attachment, syllabus processing, concept-map generation, course-profile review, course and explicit semester roadmap creation, typed session completion/mastery, and question-frequency access. Confirm that an unreviewed available profile blocks persistence, mixed semester scope is rejected, a reviewed CIE-only unit does not appear in an SEE plan, personal subjects are labeled personal, and verified catalog enrollment is unavailable when the selected scope has no approved rows. Progress and quiz endpoints remain compatibility APIs and are not part of the learner UI flow.

The readiness endpoint is `GET /health/ready`. It confirms database connectivity and reports whether Redis is available or the process-local fallback is active. The runtime gate requires the exact `ready` state. `GET /metrics` exposes HTTP request counters by route template, process-local worker outcomes, and durable PostgreSQL gauges for queue states and the oldest active lease. Set `METRICS_AUTH_TOKEN` and keep the scrape endpoint on a private network. Authorized administrators can inspect the same queue state at `/api/v1/admin/processing`.

## Roles and administration

New registrations are always students. An initial development administrator can be provisioned with `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD`; production administrators should be created through the deployment secret-management process. Administrators can manage users through `/api/v1/admin/users`. Instructors can import historical exam questions and manage course question data. All role checks are enforced on the server.

## Storage and retention

Local storage is suitable for development. Production should use an encrypted S3-compatible bucket with lifecycle rules for the configured upload and processed prefixes. Run `python scripts/purge_audit_events.py` on the retention schedule after confirming the policy with the data owner. Account deletion removes database records and storage keys immediately, subject to backup/object-storage retention policies.

## Verification commands

```bash
python -m pytest backend/tests ml/tests tests
python -m ruff check backend ml tests
python -m mypy backend/app --ignore-missing-imports
python -m pip install pip-audit
pip-audit -r backend/requirements.txt -r backend/requirements-ocr.txt -r backend/requirements-storage.txt -r ml/requirements.txt

cd frontend
npm ci
npm run build
npm audit --audit-level=high

cd ../scoring-engine
cmake -S . -B build
cmake --build build --config Release
ctest --test-dir build --build-config Release --output-on-failure

python scripts/purge_audit_events.py

# The scheduled CI backup/restore drill is defined in .github/workflows/backup-restore.yml.
python scripts/verify_release.py
```

## Incident response basics

1. Rotate `SECRET_KEY` to invalidate existing JWTs.
2. Use authenticated logout/token-version rotation, then rotate PostgreSQL, Redis, registry, and object-storage credentials when compromise is suspected.
3. Preserve application, reverse-proxy, and database audit logs.
4. Disable uploads or expensive processing if resource exhaustion is suspected.
5. Rebuild from a clean checkout with fresh dependency audits.
6. Check progress, quiz, resource, and study-plan access logs for cross-user access.

Record the incident date, affected revision, suspected data scope, containment action, credential rotations, recovery point, and follow-up remediation in the project issue tracker.
