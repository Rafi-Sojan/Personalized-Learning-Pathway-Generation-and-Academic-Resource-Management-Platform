# Test and Verification Specification

**Document ID:** ILR-TST-001
**Version:** 3.43
**Status:** Implementation-complete development baseline
**Last reviewed:** 2026-12-16

## 1. Verification objectives

Testing shall verify functional behavior, authorization boundaries, data validation, deterministic learning logic, native scoring behavior, build reproducibility, and deployment configuration. Passing tests do not constitute a security certification or production readiness approval.

## 2. Current checks

The 2026-11-07 local verification includes:

- `python -m pytest backend/tests ml/tests tests -q`: 55 passed and one PostgreSQL/Redis integration test skipped because `INTEGRATION_TESTS` was not enabled.
- Focused regressions cover seed-free account/course setup, complete account export and foreign-key-safe deletion, external review anonymization, private-file deletion, multi-day roadmap segmentation, partial-preview disclosure, duplicate-paper object cleanup, Python/native scoring parity, solution-page exclusion, RVCE question-number variants, printed CIE/SEE detection, strict paper/course identity, hierarchical syllabus parsing, and manual question remapping.
- Course-onboarding regressions cover RVCE alias normalization, branch/scheme validation, duplicate subject rejection, personal-origin responses, syllabus upload status, verified-enrollment catalog provenance, and the configured page limit against the inventoried syllabus books.
- Learning-engine v2 regressions cover specific-versus-generic concepts, derived acronyms, multi-topic ambiguity, hierarchy context, same-name ambiguity, OCR/spelling damage, no-evidence abstention, bounded matcher metadata, source-aware concept identity, taxonomy-driven classification, crosswalk validation, deterministic graph order, downstream unlock priority, and cycle rejection.
- Ruff passed across backend, ML, tests, and the root test configuration. Mypy passed across 52 backend source files.
- The computed eight-case matcher fixture passed precision, recall/F1, exact/status/abstention accuracy, and MRR at `1.0`, with `0.625` accepted-match coverage. The fixture is synthetic regression evidence only.
- `scripts/verify_release.py` passed with 65 controlled artifacts, 320 Python docstrings, 78 frontend function comments, two C++ API comments, immutable workflow pins, the service-test import path, and a digest-pinned frontend runtime checked.
- The TypeScript/Vite production build passed and 20 JavaScript assets stayed within the bundle budget.
- All seven Playwright scenarios reported `ok`, including accessibility, successful-login redirect, syllabus intake, the legacy resource redirect, and branch-scoped personal-subject creation. The full process used local Node 24.11.1/npm 11.6.2, which are below the declared minimum, and required termination after reporting. The targeted subject scenario exited cleanly; targeted login also reported `ok` but retained the same runner-exit limitation. A live isolated-database walkthrough verified login, creation, origin labeling, syllabus deep linking, and empty verified-catalog behavior. The pinned CI toolchain remains required for clean candidate acceptance.
- `database/init.sql` matched every SQLAlchemy table, column, and named index across the 16-table/45-index model. Migration `0013_matcher_evidence` passed a fresh-database upgrade, downgrade to `0012`, and re-upgrade on SQLite. Upgrading both an isolated copy and the root local `0012` database retained all six historical-question rows with non-null metadata. The candidate PostgreSQL migration gate remains required.
- The prior 2026-11-06 native scorer test compiled and ran with `g++ -std=c++17 -Wall -Wextra -Werror`; native tests were not rerun on 2026-11-07.

Two supplied RVCE-format PDFs were also used for deterministic, read-only parser checks. The 20-page combined CIE/scheme/SEE packet explicitly declares `21CS45` and produced 64 question rows: 19 Part A quiz items, 45 main questions, 32 CIE/test rows, and 32 SEE rows, with zero scheme/solution prompts. Selecting course `AI253IA` from the separate supplied 96-page 2022 AI/ML third-year scheme produced 106 teaching concepts: 19 roots and 87 children, with zero outcome, lab, rubric, or marks-distribution concepts. The course-identity guard prevents these two different subjects from being combined. These checks establish behavior on the observed layouts only; they are not a human-annotated precision/recall benchmark, source-authorization decision, or academic acceptance.

The failed GitHub integration run `42335747397` was reproduced locally without `PYTHONPATH=backend`: collection/setup and session teardown both failed with `ModuleNotFoundError: app`. The same command with the path configured reached the expected service-gated skip, and the integration workflow now supplies that path. A real PostgreSQL/Redis rerun remains required because this workstation does not provide Docker services. The failed security run `42335747431` was also reproduced: Trivy reported 67 fixed HIGH/CRITICAL findings for the former frontend runtime and zero for the exact replacement digest. Dependency audits, Compose runtime checks, DAST, Lighthouse, backup/restore, and the complete Release gates workflow were not otherwise executed in this local pass. Their CI and external evidence requirements remain open.

### 2.1 Course-aware roadmap verification added 2026-11-10

The roadmap-v3 change adds focused regression coverage for:

- syllabus aliases, L:T:P and L/T/P/EL extraction, ordered unit sequence, explicit CIE-only scope, outcomes, and visible workload-reconciliation issues;
- source unit order as a hard constraint and rejection of accepted dependencies that reverse that order;
- exact typed-activity minute allocation, course-type mixes, Part A retrieval evidence versus Part B main-question evidence, bounded mastery factors, assessment-mode exclusion, unavailable weekdays, capacity failure, and balanced semester interleaving;
- API profile-review gating and bounded corrections, SEE exclusion from coverage and revision, typed persisted items, active-plan restoration with weekday constraints, session completion/reopening, mastery validation, and explicit same-scope semester selection;
- migration `0014` upgrade, downgrade to `0013`, and re-upgrade in both backend and release workflows.

Observed locally: `python -m compileall -q backend ml tests scripts conftest.py` passed; `python scripts/verify_release.py` passed with 73 controlled artifacts, 393 Python docstrings, 91 frontend function comments, and two C++ API comments; the frontend production build passed with 20 JavaScript assets within budget; the SQL bootstrap executed in memory with 16 tables and 48 declared indexes; direct parser/profile and scheduler smoke calls returned the expected aliases, ordered units, 120 exact activity minutes, Part A/Part B evidence split, and 115/55 low/high-mastery factors. The complete Python/API suite, Ruff, mypy, and Alembic lifecycle were not executable in this workstation's MSYS Python because the pinned Pydantic/SQLAlchemy dependency stack could not install for that platform. They remain pending until a compatible Python 3.12 environment or CI records the result. This distinction is mandatory; compilation is not a passing test suite.

### 2.2 Local maintenance verification added 2026-11-24

The local maintenance pass made course-card navigation retain the selected owned subject when opening syllabus, concept-map, and question-frequency flows; it also clears subject-creation fields after a failed optional syllabus upload so a retry cannot accidentally submit a duplicate subject. The roadmapping UI now treats API date-only values as local calendar dates rather than parsing them as UTC. Shared remote-view state clears old course data and errors before a replacement request finishes, and catalog enrollment remains disabled until the current branch/scheme/semester scope has loaded successfully.

- `npm run build` passed, and its bundle check reported 20 JavaScript assets within the configured budget.
- `npm run test:e2e` passed all 11 Chromium scenarios, including subject-specific deep links, failed optional-upload recovery, stale-catalog rejection, and clearing a prior concept map while a replacement subject is loading. The local Node `24.11.1`/npm `11.6.2` remain below the declared CI toolchain, so these are regression results rather than release-candidate acceptance evidence.
- `npm audit --audit-level=high` reported zero vulnerabilities against the locked frontend dependency tree.
- `cmake` with the available MinGW GCC `15.1.0` built the native scorer, and `ctest` passed its one registered scorer test. The Visual Studio generator could not access the sandboxed Windows SDK path, so the MinGW result is the observed local native evidence.
- `python -m compileall -q backend ml tests scripts conftest.py` and `python scripts/verify_release.py` passed; the latter observed 73 controlled artifacts, 398 Python docstrings, 96 frontend function comments, and two C++ API comments.
- Backend tests, Ruff, mypy, Alembic lifecycle checks, and the Python dependency audit were not run: this workstation only has MSYS Python, whose `mingw_x86_64_ucrt_gnu` wheel tag cannot install pinned binary dependencies. `scripts/check_environment.py` now fails before installation with that specific remediation. A supported CPython 3.12 environment or CI is still required for those checks.

### 2.3 Parser provenance and unit-heading verification added 2026-11-24

The deterministic parser regressions now cover a numbered Part B question that continues onto a later page, preserves the first page as provenance, receives marks on the continuation page, and remains attributed to the assessment printed when the question began. They also cover removal of a repeated semester-end page header and a repeated same-Part header from continuation text, prevent a standalone Part B subpart from inheriting a Part A major number, and require an actual solution-page heading before discarding a page that mentions “scheme of evaluation.” Syllabus regressions cover parenthesized unit hours and common Roman/numeric UNIT, MODULE, and CHAPTER heading punctuation variants. The printed unit number is asserted as the grouping label, while a printed heading title is asserted as a topic.

- A dependency-light direct smoke exercised both parser families against these variants and passed.
- `python -m compileall -q backend ml tests scripts conftest.py` passed.
- `python scripts/verify_release.py` passed with 73 controlled artifacts, 403 Python docstrings, 96 frontend function comments, and two C++ API comments.
- These observations are not a substitute for the full backend/ML test suite. That suite, Ruff, mypy, migration lifecycle checks, and dependency audit remain pending a supported CPython 3.12 environment or CI.

### 2.4 Extraction-integrity verification added 2026-11-24

Syllabus, exam-PDF, offline-PDF, and OCR extraction paths now reject an input if the configured total extracted-character limit would be exceeded. The previous behavior could silently retain only an initial prefix, which is unsafe for content mapping because a partial source can look valid. A failed syllabus worker records its bounded processing error and follows the existing retry/dead-letter policy. A failed exam import returns `413` before it creates a private source object or question records.

- Regression fixtures assert that oversized offline text raises a clear limit error, syllabus processing leaves no partial processed file, and PDF exam import returns `413` with the configured text limit.
- The dependency-light oversized-text smoke and Python compilation passed locally. Full service-route execution remains pending the supported CPython environment or CI described above.

### 2.5 Upload-storage consistency verification added 2026-11-24

Syllabus and generic PDF uploads write the private object before the relational metadata can be committed. Both routes now roll back the database session and attempt deletion of that object if the subsequent operation fails. The original failure remains the API failure; a cleanup failure is logged for operational follow-up rather than masking it.

- A syllabus-upload regression simulates record creation failing after object storage succeeds and asserts one matching put/delete pair.
- This regression is syntactically compiled locally. It requires the unavailable full backend test environment for route-level execution.

### 2.6 Repeated-unit continuity verification added 2026-11-24

Syllabus parsing now treats an immediately repeated printed unit label as a continuation rather than a new sequence. The continuation annotation itself is never emitted as a concept. When a delimited child topic appears after the page break, its candidate keeps the page on which it is printed while the unit retains its original sequence and profile hours.

- A regression fixture asserts the merged unit/profile, absence of a “continued” topic, and page-two provenance for the continuation child.
- The dependency-light parser/profile smoke and Python compilation passed locally. Full backend test execution remains pending the supported CPython environment or CI.

### 2.7 Three-digit question-number verification added 2026-11-24

The question parser accepts one- through three-digit major and decimal/subpart numbers. This supports large objective sections while retaining the four-digit-year exclusion that prevents a leading academic year from becoming a question row.

- A regression fixture confirms that `100.` is captured with its marks and `2026 Academic Year` is not.
- The dependency-light parser smoke passed locally. Full backend/ML suite execution remains pending the supported CPython environment or CI.

### 2.8 Final local ingestion-integrity verification added 2026-11-24

The final dependency-light smoke exercised cross-page CIE question provenance, repeated header filtering, question marks on a continuation page, a legitimate prompt containing “scheme of evaluation,” three-digit numbering with a four-digit year excluded, repeated-unit continuation/profile merging, child page provenance, and fail-closed oversized text. It passed.

- `python -m compileall -q backend ml tests scripts conftest.py` passed.
- `python scripts/verify_release.py` passed with 73 controlled artifacts, 419 Python docstrings, 96 frontend function comments, and two C++ API comments.
- `python -m pytest ml/tests/test_pipeline.py -q` could not start because MSYS Python has no `pytest`. The repository `.venv` launchers point to a missing `C:\Users\Rafi Sojan S\AppData\Local\Programs\Python\Python312\python.exe`; it is not a usable supported runtime. This is an environment blocker, not passing suite evidence. Use a fresh official CPython 3.12 environment or CI for the complete backend/ML, lint, type, migration, and dependency-audit gates.

The same pass also adds a controlled `413` response for OCR extraction-limit failures. The associated route regression mocks an image-only PDF and OCR overflow; it remains pending full backend execution with the supported runtime.

### 2.9 RVCE academic-review packet verification added 2026-11-24

`scripts/export_rvce_review_packet.py` validates the existing candidate set before generating deterministic UTF-8 CSV worksheets. It does not select an authoritative course title, branch mapping, or reviewer decision. The generated packet has separate candidate and conflict files, blank decision fields, and source filename/page/checksum/URL on every row. It exclusively creates exporter-owned files and fails closed when a completed worksheet is already present.

- The local export generated 207 candidate rows and two conflict rows under ignored `review-packets/` output.
- A repository regression asserts blank decision fields, preserved provenance, and that a repeated export raises `FileExistsError` without altering the existing worksheet; full pytest execution remains pending the supported CPython runtime or CI.

### 2.10 Five-phase execution evidence added 2026-11-24

The current five-phase program distinguishes evidence that was freshly observed from unsupported local gates. `python scripts/check_environment.py` correctly rejected the available MSYS Python 3.12.11; no official CPython installation, working project virtual environment, Python package manager, or Docker runtime is available on this host. The full backend/ML, Ruff, mypy, Alembic, PostgreSQL/Redis integration, Compose, DAST, and backup/restore gates therefore remain unexecuted locally.

- `python scripts/evaluate_learning.py ml/evaluation/benchmark.example.json` passed all configured release thresholds: mapping F1, matcher precision/F1/abstention accuracy, and ranking NDCG were each `1.0`; matcher coverage was `0.625`. This remains synthetic regression evidence, not RVCE academic validation.
- `python scripts/validate_rvce_courses.py database/rvce_course_candidates.json` passed for all 207 source-backed candidate rows.
- `npm run build` passed with 20 JavaScript assets inside the configured budget; `npm audit --audit-level=high` reported zero vulnerabilities; and all 11 Chromium Playwright scenarios passed. The local Node `24.11.1`/npm `11.6.2` are below the declared CI versions, so CI remains the release-candidate authority.
- A fresh MinGW GCC `6.3.0` CMake build in `scoring-engine/build-mingw` and its registered CTest passed. The default Visual Studio generator could not read a sandboxed Windows SDK path; its stale existing test binary is not counted as fresh build evidence.

### 2.11 Release-environment preflight added 2026-11-25

`scripts/check_release_environment.py` provides a no-install, no-network gate for local release verification. It rejects an unsupported Python interpreter, Node/npm lower than the versions declared by `frontend/package.json`, and a missing or unavailable Docker daemon. `make release-environment` invokes it. This prevents an apparently successful partial local check from being mistaken for evidence that Compose, PostgreSQL/Redis integration, DAST, backup/restore, or the pinned browser toolchain were runnable.

- On this host the preflight is expected to fail: available Python is unsupported MSYS CPython, Node `24.11.1` and npm `11.6.2` are below the declared toolchain, and Docker is absent. The output is an actionable prerequisite record, not a release failure in application code.

### 2.12 Backup/restore artifact hardening added 2026-11-25

The PostgreSQL backup utility now rejects overwrite and incomplete-path collisions, writes a temporary custom-format dump before atomically publishing it, records a SHA-256 sidecar, and requests owner-only permissions where supported. It removes credentials from PostgreSQL utility command arguments and passes a URL password only through the child environment. Restore requires a matching sidecar by default, validates the archive with `pg_restore --list`, requires the exact configured database name, stops at the first restore error, and does not replay ownership or grant state. The scheduled CI drill now exercises that guarded restore path against a separate `learning_restore` database and asserts that a seeded non-login sentinel user survives the round trip. The Compose release gate independently checks a SHA-256 dump, archive readability, fail-fast/no-owner restore, and the same sentinel-row survival.

- The dependency-free checksum and password-redaction regression compiled and passed as a direct helper smoke. The actual PostgreSQL backup/restore drill remains pending Docker-enabled CI or staging evidence; local compilation or sidecar validation is not a substitute for that service-backed exercise.

### 2.13 Academic-review packet export added 2026-11-25

`scripts/export_academic_review_packet.py` makes authenticated read-only API calls for one owned course and exports syllabus-record, concept, question, and active-roadmap worksheets. Every applicable row retains a source resource/document/page or roadmap evidence coordinate, while reviewer decisions, reviewer identity, date, and notes begin blank. The bearer token is accepted only through `ILR_REVIEW_API_TOKEN`; packets are generated under ignored `review-packets/` output. The exporter neither calls a mutation endpoint nor interprets a blank field as approval. It exclusively creates its CSVs and manifest, preserving existing reviewer evidence and cleaning only an incomplete new file it created after a write error.

- A deterministic fixture regression checks all four worksheet counts, syllabus filename/page provenance, matcher-metadata serialization, blank reviewer fields, the packet manifest, and collision rejection without worksheet mutation. The local dependency-free exporter smoke is executable without a running backend; end-to-end authenticated export remains pending the supported backend runtime or CI/staging.

### 2.14 Learner onboarding handoff verification added 2026-11-25

The browser acceptance suite now covers the successful primary learner handoff: an authenticated learner selects a branch/scheme/semester, creates a personal subject, attaches a syllabus PDF, receives a status confirmation, and is given the source-processing deep link for that exact newly created subject. This complements the existing failed-optional-upload recovery scenario, which proves the subject persists without allowing a duplicate-form retry.

- `npm run test:e2e` passed all 14 Chromium scenarios in 16.4 seconds, including a delayed subject change that proves old question records and frequency evidence disappear while the replacement archive loads, and a filter-contract scenario that verifies frequency and archive requests carry the same filters. `npm run build` also passed, with 20 JavaScript assets inside the configured bundle budget. These remain local regression evidence because Node `24.11.1`/npm `11.6.2` are below the declared CI toolchain; CI remains the release-candidate authority.

### 2.15 HTTP client patch review added 2026-11-25

The requirement `httpx2` is intentional: Starlette 1.10's test client imports it before the deprecated `httpx` fallback. The pin moved from `2.16.0` to `2.16.2`, whose published patch restores public type aliases that were broken in `2.16.1` and includes PyPI publish provenance. This is a source/dependency maintenance change, not evidence that the complete Python suite or dependency audit has run locally.

- Python compilation still passes. The supported CPython/CI gate must install the new exact pin, run the full TestClient-using suite, and run `pip-audit` before a release candidate may rely on it.

### 2.16 Production configuration fail-closed validation added 2026-11-25

Production startup now rejects the checked-in/development signing-secret placeholders, signing or metrics secrets shorter than 32 characters or padded with whitespace, unsupported or unnamed PostgreSQL URLs, SQLite, wildcard or malformed browser origins, origins with credentials/path/query/fragment data, and development initial-admin credentials. A valid production configuration requires an installed PostgreSQL driver URL targeting a named database, explicit HTTPS origins, a high-entropy signing key, and a separate high-entropy metrics token. Compose propagates the browser origin and metrics token to the worker, and the controlled release verifier enforces that propagation. These checks fail before the API or worker starts accepting traffic or work.

- Regression coverage constructs a secure production baseline, asserts each unsafe setting is rejected, and checks absent/wrong/correct bearer-token behavior for protected metrics. A dependency-light direct smoke accepted the secure configuration and rejected whitespace-secret, malformed database, path-bearing-origin, and invalid-port-origin cases locally. Full pytest execution remains pending the supported CPython environment or CI.

### 2.17 Distinct-exact multi-topic matcher abstention added 2026-11-25

Matcher `rvce-hybrid-lexical-v3` now treats two non-nested exact syllabus names or aliases in one question as an explicit ambiguity. This closes the case where a comparison such as “distance vector routing and link state routing” could map to the first topic solely because its score margin was `0.0841`, narrowly exceeding the normal `0.08` threshold. A generic parent phrase contained in a specific phrase, such as `Routing` inside `Distance Vector Routing`, remains eligible for the more specific automatic match.

- The source-controlled fixture now contains 10 total cases and nine matcher cases. The current run passed all configured release thresholds: mapping F1, matcher precision/F1/abstention accuracy, ranking NDCG, and historical-ranking NDCG were each `1.0`; accepted-match coverage is intentionally `0.556` because the unsafe comparison is withheld. The fixture remains synthetic regression evidence, not an RVCE academic benchmark.
- A direct dependency-light smoke passed both the retained specific-over-parent match and the new distinct-exact comparison abstention. Full pytest execution of the added regression remains pending the supported CPython environment or CI.

### 2.18 OCR release-image coverage added 2026-11-25

`backend/Dockerfile.ocr` now uses the same migration entrypoint and non-root startup shape as the standard backend image, while retaining the OCR dependency set. The security workflow now builds, high/critical-scans, and generates an SPDX SBOM for the standard backend, OCR backend, and frontend images. The controlled release verifier fails if the OCR image loses its entrypoint/zlib hardening or the workflow loses OCR build, scan, or SBOM coverage.

- Source compilation and controlled release verification passed locally. Docker is unavailable on this host, so no OCR image build, Tesseract execution, image scan, SBOM generation, or service-backed OCR workflow is claimed as locally verified. Those artifacts remain required from CI or staging.

### 2.19 Native scoring-engine regression refreshed 2026-11-25

The native scorer was configured with CMake `4.4.4` and the available MinGW GCC `6.3.0` in the ignored `scoring-engine/build-mingw` directory. The Release build completed and `ctest --output-on-failure` passed the registered `scoring-tests` test in 0.03 seconds.

- This is a fresh local native regression result. The pinned GitHub release workflow remains the authoritative candidate build because it uses its own runner/compiler image and retains the run artifact.

### 2.20 Deployment-controlled frontend CSP source added 2026-11-25

The frontend Nginx configuration is now rendered from `API_CONNECT_SRC` rather than carrying a fixed localhost-only `connect-src` list. The frontend build accepts `VITE_API_URL` and Compose declares both settings, while controlled release verification requires the runtime template, environment template entries, and Compose declarations. This preserves the local default while requiring an operator to align the approved production API origin with the browser policy.

- `npm run build` passed with the source template in place. Docker is unavailable on this host, so container template rendering and browser-policy behavior against a non-local API remain CI/staging evidence, not local proof.

### 2.21 Review-packet preservation verification added 2026-11-25

Both academic-review exporters exclusively create their CSV worksheets and manifests. Before creating a packet, they inspect every exporter-owned target path; a collision raises `FileExistsError` and leaves the prior evidence unchanged. A later CSV or manifest write error removes only the partially created output owned by that invocation. `scripts/verify_release.py` statically requires exclusive creation, collision handling, and the fail-closed diagnostic in both exporter scripts.

- `python scripts/export_rvce_review_packet.py --output-dir review-packets/overwrite-guard-smoke-20261125` generated 207 candidate rows and two conflict rows. A second invocation against the same directory was rejected, and the original candidate worksheet retained SHA-256 `DBB921B4A6E31470577237331D2D4DA3134143E54D0B5A2689E09D6B4333A97A`.
- `python -m compileall -q` over both exporters, their regression modules, and the release verifier passed. `python scripts/verify_release.py` passed with 92 controlled artifacts, 485 Python docstrings, 97 frontend function comments, two C++ API comments, and pinned workflow actions. The pytest regression suite remains pending the supported CPython environment or CI.

### 2.22 Frequency-filter consistency verification added 2026-11-25

`GET /api/v1/exams/frequency` now applies the same `year_from`, `year_to`, `search`, `topic`, `assessment_type`, and `question_format` criteria as the question archive. This prevents a visible archive filter from silently leaving unrelated verified records in the headline frequency totals or topic bars. Blank or whitespace-only text/topic criteria are ignored rather than converted into broad wildcard queries.

- The backend regression extends the reviewed Part A/Part B fixture with short-format quiz-only and combined text/topic/assessment/format frequency assertions. Its full pytest execution remains pending the supported CPython runtime or CI.
- `npm run build` passed. `npm run test:e2e` passed all 14 Chromium scenarios in 16.4 seconds, including a browser-level assertion that every active archive criterion is forwarded to the frequency request. The local Node/npm versions remain below the declared toolchain policy, so CI remains the release-candidate authority.

### 2.23 Immutable container-reference enforcement added 2026-11-25

The standard/OCR backend Dockerfiles, frontend build stage, Compose PostgreSQL/Redis services, backend integration services, backup/restore service, and ZAP DAST invocation now use versioned official-image digest references. `scripts/verify_release.py` requires every controlled reference, including the DAST workflow, so a future edit cannot silently restore a mutable tag. It also requires every controlled Markdown record to declare one unique formal `Document ID`, preventing the detected operational-record identifier collision from recurring. These controls provide reproducibility and an explicit review point; they do not replace an actual image scan or runtime exercise.

- Python compilation and `python scripts/verify_release.py` passed with 93 controlled artifacts, 487 Python docstrings, 97 frontend function comments, two C++ API comments, unique formal document IDs, and pinned workflow/container controls. Docker is not installed on this host, so image pulls, builds, Trivy scans, SBOM generation, database-service integration, Compose readiness, and ZAP execution remain pending CI or staging evidence.

### 2.24 Structural solution-heading parser regression added 2026-11-25

The question parser now treats a scheme/model-answer/answer-key/solution label as a page-role signal only before a printed Part or question number. This preserves a valid continuation such as `Model answers should ...` after a numbered question while continuing to exclude a page that is structurally headed as an answer scheme. It is a parser-conformance safeguard, not evidence that all authorized RVCE layouts have been academically accepted.

- The new deterministic regression checks a Part B question with a late `Model answers` continuation, retaining its question number, 10 marks, and complete prompt. Full pytest execution remains pending the supported CPython runtime or CI; Python source compilation and release-invariant verification remain locally available.

### 2.25 Split MODULE/CHAPTER unit-heading regression added 2026-11-25

The syllabus line coalescer previously repaired a standalone `UNIT` label split from its numeral, title, and hour cell, but not the equivalent `MODULE` or `CHAPTER` labels. That PDF text-layout asymmetry could prevent a valid numbered module or chapter from entering the unit profile, which in turn risks losing its ordering and workload evidence for roadmap generation. The bounded reconstruction rule now covers all three heading families without treating ordinary teaching prose as a heading.

- Parameterized deterministic regressions cover a split `MODULE 2: Applications (06 Hours)` and a split `CHAPTER III. Graph Theory 9 Hrs.` heading. Each asserts the source page, stable printed label, title, hours, topic sequence, and extracted planning-profile unit. A dependency-light direct smoke passed both layouts locally; full pytest execution remains pending the supported CPython runtime or CI.

### 2.26 Repeated paper-masthead continuation regression added 2026-11-25

The question parser now derives a structural paper identity from a strong question-paper masthead. A repeated header for the same paper no longer flushes an open cross-page question; CIE Roman and decimal ordinal forms are normalized so `CIE I` and `CIE 1` identify the same source paper. A different ordinal, such as `CIE 2`, remains an explicit paper boundary. This avoids silently dropping continuation text and continuation-page marks while preserving isolation between adjacent assessments.

- Deterministic regressions assert that a repeated `CIE I` / `CIE 1` masthead preserves an unfinished Part B prompt, its original page, its 10 marks, and its test classification. A paired CIE 1/CIE 2 case asserts a hard boundary. The direct dependency-light smoke passed both cases locally; full pytest execution remains pending the supported CPython runtime or CI.

### 2.27 Redis fallback expiry and recovery regression added 2026-11-25

The process-local Redis fallback now preserves the expiry contract used by cache and rate-limit keys. It removes expired local values before reuse, treats a non-positive local TTL as deletion, and clears a stale local copy after a remote Redis mutation succeeds. This prevents an outage from turning a finite cache or quota into permanent state and prevents stale local data from resurfacing when Redis later becomes unavailable again. The fallback remains intentionally process-local; it is a degraded availability mode, not a substitute for a shared production Redis service.

- Deterministic regressions construct an isolated no-network client, expire both cache and counter values, and verify remote set/delete/increment success removes stale fallback state. Full pytest execution remains pending the supported CPython runtime or CI; the module compiles and has a dependency-light direct smoke path locally.

### 2.28 API CSP localhost-removal regression added 2026-11-25

The API response CSP no longer carries development `localhost` connection origins. It permits only same-origin API-document connections; the separately rendered frontend CSP remains the controlled location for approved deployment API origins. The release verifier now requires the self-only API policy and rejects a restored localhost allowlist.

- A TestClient regression asserts the `/health` response includes `connect-src 'self'` and contains no localhost origin. Full backend pytest execution remains pending the supported CPython runtime or CI; source compilation and release-invariant verification remain locally available.

### 2.29 Shared Redis rate-limit namespace regression added 2026-11-25

Redis rate-limit keys previously embedded a Python object identity, making each API process use a different quota key. The limiter now validates a stable namespace and uses explicit `login` and `expensive` namespaces, so instances consume the same Redis quota for the same client and category. The process-local fallback remains deliberately non-distributed and is documented as degraded service.

- A deterministic mock-Redis regression creates two independent login limiter instances and asserts both increment the identical stable key. A dependency-light logic smoke, using only a minimal FastAPI import shim, passed the same stable-key assertions locally. The release verifier rejects restored `id(self)` key construction or missing required namespaces. Full pytest execution remains pending the supported CPython runtime or CI.

### 2.30 Empty review-packet directory regression added 2026-11-25

Both academic-review exporters now require a new empty output directory. Earlier protection prevented replacement of known worksheet and manifest filenames, but a directory containing unrelated retained material could still receive a mixed new packet. The catalog exporter and authenticated course-evidence exporter now reject any existing entry before creating a worksheet; the course exporter also requires `--output-dir` rather than defaulting to the shared packet root.

- Deterministic regressions place a non-exporter `reviewer-notes.txt` file in the requested target for each exporter and assert that the file survives, no worksheet/manifest is created, and the exporter raises a fail-closed `FileExistsError`. The release verifier requires the non-empty-directory diagnostic in both scripts. Full pytest execution remains pending the supported CPython runtime or CI; Python compilation and release invariants run locally.

### 2.31 Malformed cached-user frontend regression added 2026-11-25

The authenticated application shell and dashboard use the same decoder for browser-cached user metadata. Invalid JSON, arrays, primitives, and fields of the wrong type fall back to generic labels. The API enforces roles and ownership.

- A Playwright scenario initializes an access token with malformed `user` storage, stubs the dashboard dependencies, and checks the generic greeting and Account navigation. The local frontend build and all 15 Chromium scenarios passed.

### 2.32 Workspace CPython and supplied-PDF checks added 2026-11-25

- A workspace-local CPython 3.12.10 runtime ran the backend, ML, and cross-module suites with the pinned requirements and optional OCR/storage packages. Pytest reported 150 passed and one PostgreSQL/Redis integration skip. The first attempt hit a permissions error in the shared scratch directory. The passing run used a fresh `--basetemp` inside the ignored verification directory and disabled the pytest cache.
- Ruff passed over backend, ML, scripts, and tests. Mypy passed across 52 backend source files. Fresh SQLite upgrade, downgrade to `0013_matcher_evidence`, and re-upgrade reached `0014_course_aware_roadmaps`. Alembic emitted a table dependency-cycle warning during initial schema creation. `pip-audit` reported zero known vulnerabilities across the four requirements files, and `npm audit --audit-level=high` reported zero vulnerabilities in the frontend dependency tree.
- Parser regressions cover bare unit headings followed by teaching lines, CIE-numbered answer schemes, and CIE/SEE table mastheads. The 21CS45 sample returned the expected 64 rows with pages 15–18 excluded. The MA211TC sample exposed a remaining detached-column problem, quantified in `evaluation.md` §6. The new layout evaluator reproduced the counts from a checksum-bound private annotation file. The OCR tests exercise the Python extraction/fallback paths with test fixtures. Docker and a Tesseract executable are still absent from the local runtime.
- The frontend build and all 15 Chromium scenarios passed under Node 24.22.1 and npm 11.21.1. Playwright exited cleanly in the approved host run after its sandboxed run stalled during server cleanup. If a Vite server occupies the default port, set `ILR_E2E_PORT` to a free port before running Playwright. The managed test instance uses that exact port.

### 2.33 Positional question-paper import added 2026-11-25

- The complete Python suite reported 152 passed and one PostgreSQL/Redis integration skip. New tests cover positional recovery through multipart PDF import, retention of classified labels on intact pages, and OCR handling for multiple blank text layers.
- An isolated FastAPI upload with the supplied PDFs selected layout for MA211TC and plain text for 21CS45. It matched 61 of 66 annotated MA211TC identities and retained the 64-question 21CS45 baseline. Both imports kept original source links and pending review status. A four-row MA211TC check exercised syllabus processing, concept eligibility, matcher abstention, manual review, and frequency filtering. See `evaluation.md` §6.

### 2.34 Source-bound question corrections added 2026-11-25

- The Python suite passed 154 tests with one PostgreSQL/Redis integration skip. New API coverage verifies legacy duplicate detection after correction, blank-prompt rejection, reassignment to a verified topic, corrected frequency marks, and quiz/main separation. A real two-page PDF fixture verifies page bounds, source retention, and rejection of a correction from another learner.
- The SQLite migration gate passed fresh upgrade, downgrade to `0013_matcher_evidence`, and re-upgrade to `0015_exam_source_identity`. A separate seeded check kept an existing question and its edited marks across the new migration's downgrade and re-upgrade.
- The pinned frontend build and bundle check passed, along with all 16 Chromium scenarios. The question correction scenario verifies that a rejected page edit preserves the draft, a prompt edit clears its previous topic, and saving one question preserves another question's unfinished edit.

### 2.35 Missing question recovery and review added 2026-12-06

- The Python suite passed 155 tests. The PostgreSQL/Redis integration suite was skipped. Ruff, mypy, and the controlled release verifier passed. The frontend production build passed its bundle budget, and all 17 Chromium scenarios passed on the completed run.
- A synthetic table checks explicit subpart recovery and confirms that a label stays unrecovered without a corroborating sibling. The source API fixture checks private paper listing, cross-user access denial, page bounds, blank text, duplicate locations, and frequency exclusion until verification. The browser scenario checks source selection and draft preservation during an invalid-page retry.
- The checksum-bound MA211TC comparison matched 62 of 66 identities on automatic import. The isolated API archive matched 66 of 66 after four manual transcriptions, with all rows pending and frequency at zero. Simultaneous duplicate submissions returned one creation and one conflict. The 21CS45 control returned 64 rows and excluded PDF pages 15–18. See `evaluation.md` §6 for the identity metric and its limits.

### 2.36 SEE marks and printed evidence added 2026-12-06

- The Python suite passed 158 tests with one PostgreSQL/Redis integration skip. Ruff, mypy, and the controlled release verifier passed. The new fixtures cover same-page SEE mark continuations, standalone columns, competing triplets, footer exclusion, and rejection of a cross-page mark assignment. Evaluator tests cover explicit blanks, wrong values, omitted values, unmatched rows, and duplicate identities.
- The five-page MA211TC packet was annotated from the printed PDF. The selected automatic path improved from 17 to 28 exact marks without adding an incorrect value. The isolated API reproduced 62 identities, 28 marks, a clean final prompt boundary on page 5, and zero counted pending evidence. The 21CS45 control retained 64 rows and continued to exclude solution pages. See `evaluation.md` §6 for the remaining coverage gap.

### 2.37 Selective OCR for mixed question packets added 2026-12-06

- The default suite passed 160 tests with two explicit skips for real OCR and PostgreSQL/Redis. Ruff, mypy, and the release verifier passed. Regression fixtures check mixed positional and OCR extraction, physical page identity, solution boundaries, the unnumbered fallback, the shared character budget, and controlled failure without a stored PDF.
- A separate WSL Podman run built the pinned OCR image with local image ID `sha256:d147e4d08a783eb767bc06662dd5df2c6303a73e6676edd6286975697945ca17`. Tesseract 5.5.0 passed selective question import and syllabus worker extraction on a synthetic PDF with a selectable page and two image pages. The release workflow runs the same smoke test without networking.
- Disposable PostgreSQL 16.16 and Redis 7.4.12 containers used the Compose image pins. The service integration test passed. PostgreSQL upgraded from empty to `0015_exam_source_identity`, downgraded to `0013_matcher_evidence`, and upgraded again to head. The initial migration still emits a SQLAlchemy table-ordering warning for existing cyclic foreign keys. A custom-format dump passed SHA-256 verification and restored to a second database with the synthetic test row and head revision intact.
- The offline MA211TC digital benchmark matched 62 question identities and 28 printed marks as recorded in `evaluation.md` §6. Mixed-document runtime coverage uses a synthetic fixture. Representative authorized exam scans remain part of academic acceptance.

### 2.38 Integrated worker and readiness verification added 2026-12-06

- The default Python suite passed 162 tests. The optional OCR and PostgreSQL/Redis cases skip by default and were exercised separately in §2.37. The new worker-mode regression verifies that processing requests preserve an existing lease and that the metrics endpoint reports it from persistent state. Ruff, mypy, and the release verifier passed.
- A disposable WSL Podman Compose project ran the pinned PostgreSQL and Redis services, the standard backend and worker image, and the built Nginx frontend. The local configuration used prebuilt images, isolated volumes, and loopback API/frontend ports. `scripts/smoke_stack.py` passed built frontend and browser-origin checks, standalone worker processing, source-linked syllabus review, owner and cross-owner PDF access, question frequency before and after verification, roadmap persistence, and bearer-protected queue metrics.
- Stopping Redis in that disposable project produced `ready-with-redis-fallback`. Starting Redis restored `ready`. The readiness load sample used 100 requests with 10 workers. All 100 returned `ready` and p95 was 64.69 ms in the local container network. The project was torn down after the check.
- Prometheus 2.55.1 parsed the four repository rules and passed synthetic tests for terminal-failure and expired-lease firing, the configured wait periods, and an empty queue. Candidate staging measurements, scrape deployment, and alert routing evidence remain open.

### 2.39 Syllabus provenance and paired topic validation added 2026-12-06

- The Python suite passed 166 tests with the two explicitly separate container cases skipped. Ruff, mypy, and the release verifier passed. The frozen synthetic learning benchmark passed its mapping, matcher, abstention, and ranking thresholds.
- Regression coverage verifies wrapped text on its actual starting page, a concept ID and completion state surviving a word-wrap repair, specific phrase matching, abstention across independent topics, and independent scoring of missing question rows and missing or ambiguous syllabus topics.
- The paired MA211TC fixture used 39 annotated question identities and 42 candidates from the supplied syllabus. Exact suggestions increased from 4 to 11, incorrect suggestions decreased from 3 to 0, and 4 rows remained missing upstream. The isolated API reproduced the evaluator result while pending questions contributed zero frequency evidence. See `evaluation.md` §6.1 for the comparison and limits.

### 2.40 RVCE question archive pilot added 2026-12-06

- The local Python suite passed 170 tests. Real OCR and PostgreSQL/Redis were skipped in this pass. The frontend build and bundle budget passed, and 18 Chromium scenarios passed. The browser checks verify a shared unit filter and that repeat evidence requests the private PDF and opens it at the recorded page, independently of the archive's displayed rows.
- PDF import regressions cover renamed metadata-only re-exports, originals imported before `0016`, preserved counts for two genuinely separate papers, and cleanup when distinct PDF bytes yield entirely duplicate question rows. API checks exercise shared year, CIE/SEE, and unit filters, verify the repeat counts, and confirm each occurrence identifies its source PDF and page.
- The layout parser accepts a misread `(6)` label only after the same major number's `a` subpart in a positional Part B table with recognized mark columns. Aligned BT and CO cells can corroborate a displaced marks cell. A separate syllabus test confirms topic overflow returns HTTP `422` before recording a partial map.
- A fresh SQLite database upgraded through `0016_exam_pdf_page_identity`, downgraded to `0013_matcher_evidence`, and upgraded to head. A seeded `0016` downgrade and re-upgrade preserved the original PDF checksum and storage key, the reviewed question, its marks, and its original row fingerprint. The supplied MA211TC syllabus book and paper packet were tested in a separate disposable API environment. The resulting facts and academic limits are recorded in [evaluation §6.2](evaluation.md#62-ma211tc-archive-pilot).

### 2.41 Mark recovery and read-only archive review added 2026-12-06

- The Python suite passed 172 tests with the real OCR runtime and PostgreSQL/Redis cases skipped. Ruff, mypy, and the release verifier passed.
- Synthetic fixtures distinguish an M cell from a neighboring BT cell and verify that a parsed question still starts on its source page. The marks evaluator includes only unresolved rows in its review output and preserves blank reviewer decisions.
- A pre-migration SQLite duplicate fixture detected a metadata-only re-export in the same course, preserved existing review statuses, and left the database byte-for-byte intact. A read-only check of the older local archive reviewed one historical PDF and found no duplicate group or legacy source issue.
- The supplied packet's three missing rows were transcribed against their original PDF pages in a disposable API replay, and the 31 missing marks were supplied from the checksum-bound annotation. All 66 rows matched the annotated identities and marks and remained pending review. The frequency endpoint returned zero.
- The optional CPU comparison used the pinned local MiniLM artifact. The original ranking and both pretrained ranking scopes used the same 35 eligible question/topic pairs for first-choice scoring. [Evaluation §6.3](evaluation.md#63-mark-recovery-and-offline-matcher-comparison)

### 2.42 Photographed question-table recovery added 2026-12-06

- Backend tests cover failure before persistence, the shared character limit, ambiguous label reconstruction, private source retrieval, duplicate rejection, and pending-review exclusion from frequency. Chromium tests cover the import-form warning, file retention after rejection, and the review warning for a reconstructed number.
- The local Python suite passed 178 tests and skipped two service-dependent cases. All 19 Chromium tests, the production frontend build, Ruff, mypy, and the release verifier passed.
- The isolated OCR runtime passed the mixed-PDF API and syllabus-worker test. In a separate replay of the real HS251TA photo, all ten identities and marks matched the printed table. The MA211TC annotation rerun preserved its extraction baseline. [Evaluation §6.5](evaluation.md#65-photographed-table-recovery)

### 2.43 RVCE corpus corrective replay added 2026-12-06

- Regression cases cover two courses starting on one PDF page, year-prefixed stream suffixes, detached quiz labels, repeated photographed headers, and numbered main subparts. A real `22MA11C` CIE-I import returned nine pending candidates with a partial-table warning and zero frequency. The API rejected the same paper under `22MA11B`.
- Manual intake preserved the original PDF and source page, rejected an out-of-range page, and allowed additional transcriptions without adding pending rows to frequency. The isolated replay saved 65 pending transcriptions against 14 original PDFs. The learner interface test covers recovery from a failed OCR upload while retaining the selected PDF.
- The local Python suite passed 184 tests. The real mixed-PDF OCR test passed separately. The local suite skipped PostgreSQL/Redis service integration. The production frontend build, Chromium checks, Ruff, mypy, and release verification passed.
- The corrected corpus and the independently scored MA211TC packet were replayed after the parser changes. MA211TC retained 63 out of 66 matched identities, 32 exact marks, and zero incorrect marks. [Corpus findings](evaluation.md#67-corpus-review-and-corrective-replay)

### 2.44 RVCE source review and layout regressions added 2026-12-07

- Regression tests isolate scrutiny and solution pages, preserve lettered instructions with their shared-mark question, and recover detached labels without overwriting intact questions on other pages. A fixture verifies that printed alternatives stay available for review. A photographed CIE table fixture verifies recovery when the source omits a Part heading and the number column header.
- The API and browser tests cover manual scan course-code confirmation. A visible digital mismatch still returns HTTP `422`. The isolated replay retained all 15 original PDFs and 180 transcribed questions as pending. Frequency stayed at zero. The MA211TC check preserved 63 identities and 32 exact marks with zero incorrect marks.
- The local Python suite passed 189 tests. It skipped the OCR runtime and PostgreSQL/Redis service-dependent cases. The four OCR regression tests passed in the isolated OCR runtime. All 19 Chromium tests, the frontend build and bundle gate, Ruff, mypy, and release verification passed. [Corpus findings](evaluation.md#68-source-review-and-layout-reconciliation)

### 2.45 Photographed-page retry and undated archives added 2026-12-07

- The local Python suite passed 194 tests. PostgreSQL, Redis, and real OCR were exercised separately in a disposable runtime. Ten selected integration and OCR tests passed, including the undated archive, the correction gate for an unnumbered OCR alternative, and duplicate scan verification across separate PDFs. The focused Chromium flow passed with the year input left blank. The production build and bundle budget passed.
- SQLite and PostgreSQL applied `0017_nullable_exam_year`, downgraded to `0016_exam_pdf_page_identity` on fresh test data, and upgraded again. Once the PostgreSQL test stored an undated question, the migration rejected downgrade to the required-year schema.
- The authenticated source replay preserved 194 pending questions and 16 original PDFs with zero verified frequency. All 45 previously empty OCR pages received a visual role disposition. [Evaluation §6.9](evaluation.md#69-photographed-pages-and-undated-papers)

### 2.46 Repository sweep on 2026-12-11

The review started from `7208821` and inventoried 291 tracked files. It covered the API, storage and worker, RVCE parsers and data, learner UI, scoring engine, operator scripts, migrations, monitoring, and CI. The following checks used generated test accounts, disposable databases, or read-only academic source files.

| Boundary | Verification |
|---|---|
| Learner UI | 37 Chromium scenarios passed. Additional live Chromium checks covered registration from a bookmark, subject creation, a syllabus upload, roadmap loading, and sign-out against FastAPI and SQLite. The pinned frontend build passed its bundle budget. |
| Packaged learner flow | A disposable pod with PostgreSQL, Redis, API, worker, and Nginx exercised syllabus processing, question import, protected PDF retrieval, verified frequency, and roadmap generation. The packaged API validated a source page, and all 207 candidate rows passed the packaged catalog preflight. |
| Ranking | Release CTest was run with assertions compiled out. The tests check the exit status independently of assertions. Native and Python results matched on fractional progress and on equal rounded priorities. |
| Backup and restore | A failed dump, competing publishers, and a Unicode filename were exercised in isolated directories. In PostgreSQL, an intentionally dependent view caused restore to fail after cleanup had begun. The original destination row survived. Removing the dependency and retrying restored the source row. |
| Metrics and gates | Prometheus tests covered a sustained 10% error rate at ten requests per minute, an idle target, unrelated traffic, and the worker alerts. Ranking tests covered repeated recommendations and fractional years. A non-finite CLI threshold failed closed. |

The full corpus replay and remaining academic checks are recorded in [Evaluation §6.10](evaluation.md#610-repository-sweep-and-source-replay).

### 2.47 Combined CIE packets on 2026-12-15

The parser regression in `ml/tests/test_pipeline.py` covers both plain-text and table extraction. After a marking scheme, a numbered CIE or improvement “Test and Quiz Paper” heading with a printed part restarts question extraction. A Bloom's taxonomy levels footer closes the question area. A repeated quiz with the same dated text and at least two filled answer lines starts an answer segment. The next recognized paper ends that segment.

The fixture yields three questions from the CIE and one from the improvement paper. It excludes the answered copy and its continuation. A copy with only one filled answer, a different date, or a changed prompt remains eligible for extraction. The Linux backend and ML test run passed 285 tests and skipped 16 tests requiring additional runtimes or services.

### 2.48 Cross-module verification on 2026-12-16

The Windows run used CPython 3.12, the release scoring CLI and disposable storage. It passed 386 tests and skipped the two service-dependent cases for separate execution. Ruff, mypy on 53 backend files, RVCE validation on 207 candidates, the frontend production build, the 19-asset bundle check and all 43 Chromium tests passed. SQLite upgraded to `0019`, downgraded to `0013` and upgraded again.

The paper-scope API test imports a synthetic paper, checks owner isolation and invalid pages, records two branches, verifies both questions, queries overlapping scopes and removes one attribution. The browser test covers the same editing and filtering controls with simulated responses. The [academic evaluation](evaluation.md#611-ma211tc-source-comparison-on-2026-12-16) and [local staging evidence](staging-release-evidence.md) distinguish source replay from runtime verification.

## 3. Security-focused tests

The API tests verify that:

- Private routes reject unauthenticated requests.
- Invalid login credentials are rejected.
- Valid login produces a bearer token.
- Authenticated progress updates succeed.
- Roadmap generation succeeds for feasible inputs.
- Available extracted course profiles block persistence until reviewed, and mixed-scope semester requests are rejected.
- Roadmap mastery is accepted only for completion and concept state is recalculated when a session is reopened.
- Invalid upload type is rejected.
- PDF content with a misleading `.pdf` filename is rejected.
- Account export includes ingestion, plan, review, and audit records; deletion succeeds with foreign keys enabled and removes private objects.
- Failed all-duplicate paper imports leave no additional database resource or private object.
- Roadmap segments never exceed daily capacity and retain the complete concept estimate.
- SEE scheduling cannot reintroduce a reviewed CIE-only unit through final revision.

## 4. Required tests for syllabus and exam workflows

Repository tests cover the principal deterministic workflow paths. Additional release coverage remains required for:

- Syllabus-copy processing lifecycle and map-generation idempotency under a real worker/database service combination.
- PDF question-paper rejection for oversized, encrypted, unreadable, and OCR-dependent files across representative parser versions.
- Subject/topic frequency totals, per-year counts, repeated prompt counts, and year-range filters across a reviewed multi-year corpus. Deterministic route coverage exists for mapped/unmapped and quiz/main separation, but corpus-level acceptance remains open.

The dependency-free load smoke test can be run against a local API with `python scripts/load_test.py --requests 50 --workers 5`. A baseline OWASP ZAP scan is available through `scripts/run_dast.ps1` when Docker is available.

## 5. Test gaps

- PostgreSQL and Redis integration tests require service containers and are run by CI.
- OCR execution requires the optional OCR image and an installed Tesseract binary.
- The syllabus-derived concept extraction and paper-to-topic matching require evaluation on an authorized, representative RVCE corpus; source inspection and synthetic examples are not academic validation.
- Course-type activity mixes, workload apportionment, mode/mastery factors, and resulting semester schedules require APP-04 review against representative RVCE courses and learner workload expectations.
- External penetration testing remains an operational acceptance activity; the repository includes DAST automation and bounded malformed-input checks.
- Browser-level tests require the Playwright package and browser binaries; the checked-in Playwright smoke and accessibility tests run in CI with Chromium provisioning.
- The browser suite includes a mocked personal-subject flow that selects a branch scope, creates the subject, and checks the returned academic metadata; the pinned CI Node/Chromium toolchain remains the clean-exit authority.
- Lighthouse accessibility and performance thresholds are enforced by `.github/workflows/frontend-a11y-performance.yml`; the local shell has not executed the CI-only Lighthouse audit.

The Playwright smoke suite is located in `frontend/e2e/`, is invoked with `npm run test:e2e`, and is part of the frontend CI workflow. CI installs the Chromium browser before execution.
- CMake is exercised by the C++ workflow; direct `g++` compilation remains a local fallback.
- The DAST workflow is scheduled weekly and manually dispatchable. Reports are retained as workflow artifacts.
