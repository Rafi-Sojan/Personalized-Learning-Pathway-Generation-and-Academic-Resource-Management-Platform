# Repository Agent Guidance

**Document type:** Cross-model engineering instructions\
**Version:** 1.1\
**Last reviewed:** 2026-12-06\
**Applies to:** All automated and human contributors working in this repository

## 1. Purpose and authority

This file gives repository-specific instructions to coding agents. Read it together with [`CONTEXT.md`](CONTEXT.md) for the project facts and [`PLAN.md`](PLAN.md) for outstanding work. The detailed acceptance status is maintained in [`docs/remaining-targets.md`](../docs/remaining-targets.md). Open this file explicitly at the start of a new model session if your tool only discovers agent instructions at the repository root.

Follow the system and developer instructions and the current user's request. Apply this repository guidance and the applicable project specifications within that scope. Use the plan as a handoff for future work that the user authorizes.

## 2. Start-of-task procedure

1. Read this file, `CONTEXT.md`, and the relevant sections of `PLAN.md`.
2. Inspect `git status` and the files related to the request before editing. The working tree may contain ongoing work from earlier sessions.
3. Read the controlling domain document before changing security, privacy, API, database, RVCE catalog, learning-quality, accessibility, or release behavior. The document index is in [`README.md`](../README.md) and [`docs/document-control.md`](../docs/document-control.md).
4. Identify exact files and boundaries for the task. If multiple agents are used, assign non-overlapping file ownership and integrate their changes deliberately.
5. Update the applicable formal document when behavior, a decision, a target status, or acceptance evidence changes.
6. In the handoff, list changed files, decisions, checks actually run and their results, unverified behavior, and the next actionable step.

Do not reset, clean, overwrite, or mass-format unrelated files. Do not commit unless the user requests a commit. If a task requires changing existing user work, inspect that work first and preserve unrelated changes.

## 3. Product scope and decisions

- This is an RVCE-focused learning platform. The main learner workflow is subject selection, private syllabus-copy ingestion, source-aware concept mapping, study-roadmap generation, and question-paper frequency analysis.
- The uploaded syllabus copies and question papers are the academic source material. Manual management of a generic learning-resource catalog is outside the current learner workflow.
- AI-generated website links for concepts are deferred. Do not select an AI provider, add an API key, or make a network call to an AI provider unless the user makes that decision.
- Part A is classified as quiz material and Part B as main questions when the uploader or source metadata establishes that split. Preserve printed question sections and source pages. Do not infer assessment classification when the source does not support it.
- Quizzes and Progress were removed from the learner UI by product decision. Compatibility APIs may remain; do not reintroduce those screens or navigation items without an explicit request.
- The RVCE catalog is evidence-backed, and rows still require academic review. Never invent branch mappings, course identity, scheme, semester, credits, or source provenance to make a catalog appear complete.
- A development implementation baseline is not academic acceptance or production approval. Keep open evidence and external decisions visible.

## 4. Engineering conventions

### Architecture

- `frontend/` contains the React, Vite, and TypeScript client.
- `backend/` contains the FastAPI application, SQLAlchemy persistence, API schemas, services, and Alembic migrations.
- `ml/` contains deterministic preprocessing, mapping, graph, scheduling, and evaluation utilities.
- `scoring-engine/` contains the C++17 ranking component.
- `database/`, `docs/`, `scripts/`, and `.github/workflows/` contain schema references, controlled project documents, operator utilities, and CI/release gates.
- Follow the neighboring module's established patterns. Keep authorization and ownership checks on the server, validate untrusted document input, and preserve source provenance through derived data.

### Documentation and comments

- Follow [`docs/code-commenting-standard.md`](../docs/code-commenting-standard.md). Python functions use docstrings, exported and non-trivial TypeScript functions use JSDoc, and public C++ APIs use Doxygen-compatible comments.
- Comments explain purpose, constraints, side effects, ownership, provenance, security behavior, and non-obvious decisions. Update comments when behavior changes.
- Keep API documentation, database migrations, requirements traceability, and acceptance records aligned with code changes.

### Data and security

- Treat syllabus PDFs, exam papers, OCR output, and user-entered text as untrusted input.
- Keep uploads private. Do not place documents, credentials, tokens, API keys, personal data, licensed exam material, or database backups in source control.
- Preserve course ownership checks and role-based permissions. Never trust client-supplied identity, review status, or scoring claims.
- Use `.env.example` for configuration names and placeholders only. Do not copy real secrets into documentation or logs.
- Apply database schema changes through Alembic migrations. Run commands from the repository root with the intended `DATABASE_URL`; SQLite's relative path depends on the working directory. The development API may create missing tables, but `create_all` does not upgrade existing tables.

### Dependencies and verification

- Use `npm ci` for the frontend so the lockfile remains authoritative. Change dependencies only when the task requires it and record the reason.
- The documented local commands are in [`README.md`](../README.md), [`docs/operations.md`](../docs/operations.md), and [`docs/testing.md`](../docs/testing.md). Verify the active local Python, Node, and npm versions with [`scripts/check_environment.py`](../scripts/check_environment.py) when setting up a verification run. Frontend scripts are declared in [`frontend/package.json`](../frontend/package.json).
- Use focused validation that matches the change and the user's requested scope. Never state that a test, audit, build, migration, or acceptance check passed unless it was actually run and its result was observed.
- Use disposable databases, services, and storage for local integration checks unless the task names an existing environment. Verify the intended database and back it up before migrating persisted data. Record the source revision and image digests associated with candidate evidence.
- Keep local development, hosted CI, and staging results tied to the environment and artifact that produced them. Use the full image findings in the [security audit](../docs/security-audit.md) when documenting residual risk.
- External RVCE, legal/privacy, independent security, accessibility, staging, or release-owner approval cannot be replaced by local tests or model review.

## 5. Multi-model collaboration

- Give each parallel agent an explicit objective, allowed paths, expected output, and verification boundary.
- Avoid concurrent edits to the same file. If two tasks must touch a shared contract, have one owner integrate the change after both proposals are reviewed.
- Treat another model's output as a proposal until its code, assumptions, and evidence are checked against this repository.
- Before applying a patch from another model, reread the current file and diff; do not apply a stale patch over newer user work.
- Keep decisions and durable findings in `CONTEXT.md`, `PLAN.md`, or the relevant controlled document rather than relying on chat history.
- A complete handoff states: objective and status; files changed; important decisions; commands/checks and observed results; remaining uncertainty; and the next action.

