# Project Context for Model Handoffs

**Document type:** Continuation brief  
**Version:** 2.6
**Last reviewed:** 2026-12-16
**Use with:** [`AGENTS.md`](AGENTS.md) and [`PLAN.md`](PLAN.md)

| Handoff file | Use |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Component map, deployment boundaries, and ownership of data. |
| [SYSTEM-DESIGN.md](SYSTEM-DESIGN.md) | Syllabus, paper, frequency, and roadmap behavior with review and recovery rules. |
| [CHECKLIST.md](CHECKLIST.md) | Completed local checks and open acceptance evidence. |
| [AUDIT-LOG.md](AUDIT-LOG.md) | Dated findings, evidence links, and open dispositions. |

## 1. Project in one page

Intelligent Learning Roadmap is an RVCE-focused learning platform. Learners select subjects, upload and process syllabus copies, review source-aware concept maps and extracted workload profiles, generate typed course or semester study roadmaps, complete sessions with optional mastery feedback, and inspect question frequency from past papers. The platform is a development baseline; academic validation and production acceptance are still open.

The product uses uploaded RVCE syllabus copies and question papers as its primary academic material. Learners may create a private subject workspace by selecting a validated RVCE branch, scheme, and semester, then attach its syllabus immediately or later. A personal workspace is not an academically verified RVCE catalog row; catalog publication still requires source provenance and authorized review. The learner UI does not manage a generic resource library. AI-generated links to learning websites are deferred by product decision. The user clarified that Part A is quiz material and Part B is the main questions. Quiz and Progress pages were removed from the learner interface; compatibility APIs may remain.

## 2. Architecture and repository map

| Path | Role |
|---|---|
| `frontend/` | React 19, Vite, TypeScript, routing, dashboard, syllabus, concept map, roadmap, and question-frequency UI. |
| `backend/app/` | FastAPI routes, authentication, authorization, SQLAlchemy models, business services, storage and worker integrations. |
| `backend/migrations/` | Authoritative Alembic schema history. The repository head is `0019_exam_paper_scopes`. |
| `ml/` | Bounded PDF/text processing, hybrid explainable concept matching, dependency-aware prioritization, scheduling, and computed evaluation. |
| `scoring-engine/` | C++17 ranking library and CLI. |
| `database/` | SQL references, RVCE source manifests/candidate data, seeds, and diagrams. |
| `scripts/` | Setup, import, validation, processing, backup, release, and operational utilities. |
| `docs/` | Controlled architecture, API, security, privacy, operations, evaluation, and acceptance records. |
| `.github/workflows/` | Backend, frontend, C++, release, security, accessibility, and operational CI workflows. |

The system is a modular monolith: the browser calls FastAPI; the API enforces authentication and ownership, persists through SQLAlchemy, and uses deterministic Python learning utilities. PostgreSQL and Redis are provisioned by Compose. Local storage is available for development; S3-compatible private storage is supported for deployment. Redis can be unavailable in development, with a process-local fallback.

## 3. Current product and data rules

The 2026-12-16 update adds matcher `rvce-hybrid-lexical-v5`, source-backed branch and semester filters, missing-mark coverage, revised workload allocation, accessible concept lists and a catalog review worksheet. Use [the current checklist](CHECKLIST.md) and [evaluation §6.11](../docs/evaluation.md#611-ma211tc-source-comparison-on-2026-12-16) for current counts. The earlier pilot and sweep results below are historical. Do not publish or deploy externally without new authorization.

The December 11 repository sweep covers the subject-selection and ingestion UI, course and unit extraction, verified frequency, deferred private-file cleanup, and packaged catalog validation. Review the [verification record](../docs/testing.md#246-repository-sweep-on-2026-12-11) and the [source replay](../docs/evaluation.md#610-repository-sweep-and-source-replay) when resuming work.

- Preserve source document, page, syllabus version, unit, review state, and question metadata wherever available.
- Only reviewed/verified question records contribute to historical evidence and frequency rankings.
- Preserve printed assessment sections. Apply Part A/Part B classification only when source metadata or uploader input establishes it.
- Prerequisite proposals require review and cycle checks before they influence roadmap ordering.
- Printed unit sequence and accepted prerequisites are hard roadmap constraints. Frequency and mastery may prioritize only within the currently eligible unit.
- An available extracted course-planning profile must be verified before it controls persistence. Preserve aliases, L:T:P, L/T/P/EL, unit scope, warnings, and reviewer notes; profile verification is not catalog approval.
- Semester plans use only explicitly selected owned courses from one branch/scheme/semester. Never infer electives or option groups.
- Part A supports retrieval activities; verified Part B main questions affect priority. A reviewed CIE-only unit is excluded from SEE coverage and revision.
- Matcher suggestions are not academic decisions. Weak or ambiguous results remain unmapped; every imported row remains pending review, and relevance scores are not probabilities.
- Production startup is fail-closed for both API and worker: it requires distinct non-placeholder secrets, a named PostgreSQL database URL using the installed driver, exact HTTPS browser origins, and no bootstrap administrator variables. The full implementation and smoke evidence are recorded in `docs/testing.md` section 2.16.
- RVCE catalog candidates are not authoritative until reviewed. The formal register records 207 candidate rows, two quarantined title conflicts, and unresolved first-year branch mapping.
- Branch choices for personal subjects come from the controlled catalog manifest. Do not add arbitrary institutional branches or represent a learner-created subject as catalog-verified.
- The local corpus replay checked 561 added PDFs across 4,911 pages. It recorded parser coverage and review gaps. The target admission cohort, branch set, scheme, and semester scope still require RVCE approval. [Corpus evaluation](../docs/evaluation.md#66-downloaded-rvce-corpus-replay)
- AI link generation is deferred. Do not add provider credentials or place secrets in the browser.

## 4. Development workflow

Run commands from the repository root unless a command explicitly changes directory. The SQLite default is `sqlite:///./learning.db`, so its location depends on the current working directory. Keep Alembic and Uvicorn pointed at the same `DATABASE_URL` and working directory.

```powershell
# Backend environment and dependencies
python -m venv .venv
.venv\Scripts\Activate.ps1
python scripts/check_environment.py
python -m pip install -r backend/requirements.txt -r ml/requirements.txt

# Apply schema before starting the API
$env:PYTHONPATH = "$PWD;$PWD\backend"
alembic -c backend/alembic.ini upgrade head
uvicorn app.main:app --reload --app-dir backend
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

The usual local addresses are frontend `http://localhost:5173`, API `http://localhost:8000`, API docs `http://localhost:8000/docs`, and readiness `http://localhost:8000/health/ready`. Use `.env.example` as the configuration template. Never copy real values into this brief.

For a local verification request, the documented Python command is `python -m pytest backend/tests ml/tests tests`. Frontend scripts include `npm run build` and `npm run test:e2e`. The supported local verification used CPython 3.12, Node `24.22.1`, and npm `11.21.1`. Use isolated test data. Confirm the intended database and back it up before migrating persisted data. [Testing specification](../docs/testing.md) [Operations runbook](../docs/operations.md)

## 5. Current project status

The five-phase work was handed off on 2026-12-06 and the execution goal was cleared. Inspect the current working tree before starting a new task. The handoff includes changes across ingestion and mapping, the backend and learner UI, migrations, integration and OCR checks, review tooling, CI, containers, and documentation. Confirm Git status before attributing changes to a commit.

| Area | Latest observed evidence |
|---|---|
| Local quality gates | 166 Python tests passed with two service-dependent cases skipped in the default run and exercised separately. Ruff, mypy, release verification, the frontend production build, and 17 Chromium scenarios passed. SQLite and disposable PostgreSQL migration checks reached `0015_exam_source_identity`. [Testing specification](../docs/testing.md) |
| Runtime and operations | Disposable WSL Podman checks exercised PostgreSQL, Redis fallback and recovery, the standalone document worker, real Tesseract, private source access, protected metrics, question frequency, roadmap persistence, and checksum-verified restore. The local readiness sample returned 100 of 100 fully ready requests at 64.69 ms p95. Prometheus rule fixtures passed. This evidence belongs to the disposable environment. [Testing specification](../docs/testing.md) |
| Supply chain | React Router `7.18.7`, Nginx `1.30.8`, and targeted OS package updates cleared the local npm audit and all three rebuilt image gates for HIGH and CRITICAL findings with available fixes. Python reported zero advisories across 59 resolved packages. Full image reports retain 47 backend and 77 OCR findings without available fixes, including the OCR `libxml2` finding `CVE-2026-6653` rated CRITICAL by Trivy. Runtime verification of the rebuilt images, hosted candidate checks, and owner risk disposition remain open. [Security audit](../docs/security-audit.md#2026-12-06-local-verification) |
| MA211TC academic quality | The current layout recovered 66 identities, 47 exact marks and zero wrong marks. Matcher v5 made 26 correct suggestions out of 38 expected mappings, with 12 misses and zero wrong suggestions in this development sample. [Source comparison](../docs/evaluation.md#611-ma211tc-source-comparison-on-2026-12-16) |
| RVCE source review | The December 16 run checked 561 sources and 4,911 physical pages. Of 530 question PDFs, 521 yielded candidate questions. Review 167 repeated locations, the nine files with no candidates and the unnumbered syllabus sections. [Corpus replay](../docs/evaluation.md#612-corpus-replay-on-2026-12-16) |
| Acceptance | The formal register tracks candidate CI and staging verification, academic scope and catalog approval, source rights and corpus review, security risk disposition, privacy, manual accessibility review, and the release decision. [Completion and acceptance register](../docs/remaining-targets.md) |

### Implementation history

- The 2026-11-06 repository correction pass removed seed-data assumptions from tests, completed account export/deletion coverage, split full roadmap estimates across days, added failed-paper object cleanup, aligned Python/native scoring, replaced the demo leaderboard with a private learner summary, synchronized `database/init.sql`, normalized frontend API errors, and added frontend security headers.
- Local evidence for that pass is 32 passed and one skipped Python test, passing Ruff/mypy/release verification, a passing frontend production build, a 16-table model/schema match, and a strict-warning native scorer test. Five browser scenarios reported `ok`, but the unsupported local Node 24.11.1 runner required termination after reporting; clean completion remains a pinned CI requirement.
- The 2026-11-07 ingestion correction made question parsing page-aware, excludes solution/scheme ranges, recognizes RVCE numbering and structural CIE/SEE headings, rejects explicit paper/course-code mismatches, maps only to verified current-syllabus concepts, exposes manual remapping, and reports mapped/unmapped frequency totals. Syllabus parsing now builds unit-scoped heading/child hierarchies, excludes non-teaching tails, and leaves every extracted row pending review. The concept map displays unit, page, hierarchy, and review state.
- The 2026-11-07 onboarding slice added learner-created branch/scheme/semester subject workspaces, optional syllabus attachment during creation, syllabus deep links, verified-catalog availability previews, course-origin provenance, and migration `0012_course_academic_scope`. The configured PDF ceiling is 200 pages so both inventoried first-year syllabus books fit within the bounded processor.
- Read-only checks on the two supplied files produced 64 clean `21CS45` questions (19 quiz, 45 main; 32 CIE/test, 32 SEE) and 106 separate `AI253IA` concepts (19 roots, 87 children) without scheme/rubric contamination. These are different subjects and the API now prevents combining them. After the onboarding slice, the full local suite recorded 39 passed/1 skipped, with passing Ruff, mypy, release verification, frontend build/bundle checks, schema consistency, and migration lifecycle checks. Seven Playwright scenarios reported `ok`, but the below-policy Node/npm runner required termination after reporting; the targeted subject scenario exited cleanly, and the isolated live walkthrough succeeded. Pinned CI remains required. These are implementation checks, not academic acceptance.
- The 2026-11-07 learning-engine v2 pass added `rvce-hybrid-lexical-v2` (corpus rarity, token-boundary phrases, derived acronyms, OCR-tolerant similarity, hierarchy context, bounded work, and conservative abstention), durable ranked matcher evidence, unit/parent-aware concept identities, and `rvce-evidence-priority-v2` roadmap scoring. The computed eight-case synthetic matcher fixture scored 1.0 on precision, recall/F1, accuracy, abstention/status accuracy, and MRR at 0.625 coverage. Local checks recorded 55 passed/1 skipped Python tests plus passing Ruff, mypy, frontend build/bundle, and migration `0013` fresh/downgrade/re-upgrade checks. These results prevent engineering regressions; APP-01, APP-02, and EVAL-01 remain open for authorized academic evaluation.
- Matcher `rvce-hybrid-lexical-v4` adds exact multiword phrases from qualified syllabus labels and keeps abstention for distinct competing topics. The frozen nine-case matcher fixture passed. The paired evaluator includes missing question rows in the end-to-end recall denominator. [Paired topic comparison](../docs/evaluation.md#61-paired-ma211tc-topic-comparison)
- Question Frequency clears old question rows, topic counts, and reviewer concepts when the learner changes subject and ignores late responses for the previous subject. Year, prompt-text, topic, assessment, and format filters constrain the archive and frequency response identically. The browser suite covers both behaviors. [Testing specification](../docs/testing.md)
- Both academic-review packet exporters are fail-closed for reviewer evidence: they exclusively create their worksheets and manifest, reject every existing exporter-owned target, and clean up only a newly created partial file after a write failure. A direct catalog smoke generated 207 candidate rows and two conflicts, then rejected a repeated export while preserving the original candidate worksheet SHA-256. See `docs/testing.md` section 2.21 and `docs/academic-review-protocol.md`.
- The release verifier enforces versioned digest pins for backend and OCR images, frontend build and runtime images, Compose and service-test PostgreSQL and Redis, and the DAST runner. The security workflow now runs independent Python and npm audits and a three-image matrix. The stable `dependency-and-container-scan` check aggregates their results. The workflow retains the full HIGH and CRITICAL report and an SPDX SBOM for each successful build. [Deployment and release specification](../docs/deployment-and-release.md)
- The 2026-11-10 roadmap-v3 pass added alias-aware course-profile extraction, visible workload anomalies, profile review/audit, hard unit ordering, reviewed CIE/SEE scope, course-type activity mixes, explicit revision time, unavailable weekdays, balanced explicit semester plans, typed source/evidence-bearing sessions, and completion/mastery feedback under migration `0014_course_aware_roadmaps`. Python compilation, direct parser/scheduler smoke checks, release invariant verification, and the frontend build passed. The expanded Python/API tests, Ruff, mypy, and migration lifecycle could not run in the available MSYS Python because the pinned binary dependencies do not support that environment; backend/release CI now runs the `0014` lifecycle. APP-04 and candidate verification remain open.
- Historical GitHub runs `42335747397` and `42335747431` failed in service integration and the frontend image scan, respectively. The integration workflow now supplies `PYTHONPATH=backend`. The local security record contains the Nginx remediation history and the subsequent update to `1.30.8`. A hosted run for the intended candidate remains required for DEV-01. [Security audit](../docs/security-audit.md)

### Historical local database and service notes

On 2026-11-03, the local root `learning.db` was found at revision `0010` while the development app had already created an empty `syllabus_records` table. Migration `0011` was made tolerant of that existing table/index state and applied to the root database. The API was restarted; `/health/ready` returned HTTP 200 with `ready-with-redis-fallback`, and the frontend root returned HTTP 200. The browser session was redirected to sign-in after the restart. A 299-topic dashboard load was observed after the schema migration, and the roadmap preview was updated to honor available daily capacity. Recheck the current migration revision, service processes, sign-in state, and roadmap preview before relying on this historical runtime snapshot.

A pre-migration copy was created as `learning.db.before-0011.bak`; `.gitignore` excludes `*.bak`. Keep database backups local and protected.

On 2026-11-06 no API or frontend service was running during the initial repository inspection. The correction pass used isolated temporary test storage/database state and did not mutate the root `learning.db`. Recheck live services and migration identity before relying on the earlier 2026-11-03 runtime observation.

On 2026-11-07, after fresh and legacy migration lifecycle checks passed, the root `learning.db` was copied to `learning.db.before-0012.bak` and upgraded from `0011_ingestion_provenance_review` to `0012_course_academic_scope`. The post-migration check reported head `0012`, retained the existing single course, and backfilled it with `origin=personal`. Both local servers used for the isolated live walkthrough were stopped afterward.

The read-only root database check on 2026-12-06 showed `0014_course_aware_roadmaps`. It contained one retained historical PDF and 24 historical question rows. The duplicate audit found no matching paper groups and no unresolved legacy source reads in that scope. The `0016` migration checks used disposable SQLite databases. Confirm the intended database and create a backup before migrating persisted data. [Operations runbook](../docs/operations.md#historical-paper-duplicate-review)

## 6. Source documents to consult

| Question | Source of truth |
|---|---|
| What remains and what evidence closes it? | [Completion register](../docs/remaining-targets.md) and [handoff plan](PLAN.md). |
| How is RVCE material imported and reviewed? | [RVCE catalog](../docs/rvce-catalog.md), [ingestion specification](../docs/syllabus-and-paper-ingestion.md), and [academic review protocol](../docs/academic-review-protocol.md). |
| What API behavior is supported? | [API specification](../docs/api-specification.md) and [API routes](../backend/app/api/v1/). |
| What is the schema and migration procedure? | [Database design](../docs/database-design.md), [migrations](../backend/migrations/), and [operations](../docs/operations.md). |
| What security and privacy conditions apply? | [Security specification](../docs/security.md), [security audit](../docs/security-audit.md), [privacy assessment](../docs/privacy-impact-assessment.md), and [data protection](../docs/data-protection.md). |
| How should code comments and checks be handled? | [Commenting standard](../docs/code-commenting-standard.md), [testing specification](../docs/testing.md), and [CI workflows](../.github/workflows/). |
| Where is release verification recorded? | [Staging evidence](../docs/staging-release-evidence.md), [release acceptance](../docs/release-acceptance.md), and [operational readiness](../docs/operational-readiness.md). |

## 7. Handoff format

When handing work to another model or maintainer, provide the requested outcome, current status, files changed, important decisions, checks actually run and their results, remaining risks or uncertainty, and the next concrete action. Include file paths and relevant document IDs. Do not rely on this chat being available.

