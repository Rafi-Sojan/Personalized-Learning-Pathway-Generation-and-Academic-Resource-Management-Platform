# Project Plan and Outstanding Targets

**Document type:** Cross-model project plan  
**Version:** 2.8
**Plan snapshot:** 2026-12-16
**Status:** Handoff after the local verification pass. The previous execution goal was cleared. Candidate verification and external acceptance remain open.
**Status authority:** [`docs/remaining-targets.md`](../docs/remaining-targets.md)

## 1. Objective

Deliver an RVCE-focused learning platform whose syllabus-derived concepts, roadmaps, and historical question frequencies have traceable sources and have been validated by the appropriate academic, data, security, privacy, accessibility, and operations owners.

The repository contains a broad development implementation. Work is complete only when both repository checks and required external evidence are recorded. Do not describe the project as production-ready solely because the application builds or runs locally.

The learner onboarding implementation supports private branch/scheme/semester subject creation and immediate syllabus attachment. Learning-engine v2 adds explainable hybrid matching, conservative abstention, source-aware repeated-topic identity, and evidence priority. Roadmap v3 adds reviewed course profiles, hard unit/dependency order, typed course activities, CIE/SEE modes, explicit semester balancing, capacity constraints, revision allocation, and mastery feedback. These repository changes do not close RVCE-01 through RVCE-04 or APP-01/APP-02/APP-04/EVAL-01: official scope, catalog publication, and academic quality remain controlled by authorized evidence and review.

The question archive follows the MA211TC pilot sequence recorded in the [checklist](CHECKLIST.md#ma211tc-question-archive). Local evidence covers paper deduplication, unit filters, topic frequency, repeated wording, and source links. The next quality milestone uses authorized held-out RVCE papers to evaluate missing labels, marks, and topic-matcher recall.

### 1.1 Five-phase handoff

| Phase | Repository-controlled outcome | Current evidence or boundary |
|---|---|---|
| 1 — Verification environment | Check code, migrations, client, worker and images. | 386 tests passed with two gated cases confirmed separately. Chromium passed all 43 scenarios. See [testing](../docs/testing.md#248-cross-module-verification-on-2026-12-16). |
| 2 — Academic quality | Repeat extraction and matching against annotated material. | MA211TC yielded 66 identities, 47 exact marks and 26 correct mappings. Review the omissions and evaluate unseen material. [December evaluation](../docs/evaluation.md#611-ma211tc-source-comparison-on-2026-12-16) |
| 3 — Academic review workflow | Source-linked catalog, syllabus, question, and roadmap decisions can be reviewed without inventing academic authority. | Candidate/conflict and authenticated course-evidence packets support row-level review. Reviewers can correct or transcribe source-linked questions and verify each row before it affects evidence. Authorized reviewers must complete the packets and record decisions. |
| 4 — Staging and release operations | Exercise migrations, database, worker, access, OCR, metrics, load and restore. | [Isolated staging](../docs/staging-release-evidence.md#6-local-rehearsal-on-2026-12-16) passed. Hosted checks, independent assessment, privacy and owner sign-off remain separate. |
| 5 — Learner workflow refinement | Validated findings are reflected in the accessible learner experience without introducing deferred AI-resource behavior. | Existing flow is browser-regression covered, including stale-subject protection, archive/frequency filter alignment, and malformed cached-user resilience; human accessibility and product acceptance remain open. |

## 2. Recommended work sequence

### Phase A — Establish scope and evidence rights

| ID | Target | Current status | Closure evidence |
|---|---|---|---|
| RVCE-01 | Select the admission cohort, branches, scheme year, and semester scope. | Open; RVCE academic decision required. | Dated scope record naming the cohort, branch set, scheme, and semesters. |
| DATA-01 | Confirm source authorization and syllabus-set completeness for that scope. | Open; RVCE data-owner confirmation required. | Authorization or provenance note plus a signed completeness statement. |

These decisions define which catalog rows and source documents can be reviewed. An inventory of files alone does not establish institutional completeness or permission to use them.

### Phase B — Review and publish the RVCE catalog

| ID | Target | Dependency | Closure evidence |
|---|---|---|---|
| RVCE-02 | Review the 207 extracted candidate rows for identity, title, credits, semester, and source-page accuracy. | RVCE-01, DATA-01 | Row-level reviewer, date, decision, and source reference; only approved rows are published. |
| RVCE-03 | Resolve the two quarantined same-identity/different-title conflicts. | Authoritative RVCE decision | Recorded disposition for each conflict and validated source page. |
| RVCE-04 | Map first-year `BE-UNMAPPED` rows to applicable selected branches and verify catalog coverage. | RVCE-01, RVCE-02 | Approved branch mappings and coverage report listing unresolved rows. |

Keep uncertain records pending review. Do not infer a conflict resolution or branch mapping from course names alone.

### Phase C — Validate learning and question-paper quality

The December 16 handoff includes a [catalog coverage report](../docs/academic-review-protocol.md), [source comparison](../docs/evaluation.md#611-ma211tc-source-comparison-on-2026-12-16), [feasibility tests](../docs/course-roadmaps.md) and [browser checks](../docs/accessibility-and-performance.md). Hosted CI was excluded from this local pass.

| ID | Target | Dependency | Closure evidence |
|---|---|---|---|
| APP-01 | Evaluate syllabus extraction and concept mapping on representative RVCE syllabi. | Approved scope and source set | Human-annotated expected topics, extraction precision/recall, unit/page provenance review, and correction decisions. |
| APP-02 | Evaluate question parsing and topic-frequency attribution on authorized RVCE past papers. | Authorized paper corpus; APP-01 topics where needed | Part A/Part B and OCR review, row-level parsing review, topic-mapping agreement, and year-frequency baseline. |
| EVAL-01 | Establish a licensed or otherwise authorized, de-identified historical-question benchmark. | Data-owner approval | Corpus authorization, version and de-identification record, benchmark report, metric thresholds, and reviewer decision. |
| APP-03 | Filter retained papers by program, scheme and semester. | Implemented with migration `0019` and owner-supplied page evidence. | Local API and browser regressions pass. Validate the tags on approved pilot papers. |
| APP-04 | Validate extracted course workload and generated course/semester roadmaps across representative RVCE course types. | Approved syllabus scope and academic/learning-quality reviewers | Human profile annotations, schedule/workload comparisons, feasibility and usefulness thresholds, correction decisions, and reviewer acceptance. |

The current product rule is Part A = quiz and Part B = main questions when the source or uploader establishes those sections. Frequency claims must remain traceable to reviewed records mapped to verified concepts in the current syllabus version. The nine computed matcher cases and supplied-layout checks are regression anchors, including abstention for a distinct-exact multi-topic comparison, but they do not close APP-01, APP-02, or EVAL-01 without authorization, row-level academic annotations, agreement metrics, calibration review, and accepted thresholds.

### Phase D — Complete independent readiness reviews

| ID | Target | Accountable role | Closure evidence |
|---|---|---|---|
| DEV-01 | Verify the implemented core platform and operational controls at a release candidate. | Project maintainer | Passing Release gates workflow with retained test and build artifacts. |
| SEC-01 | Assess the deployed release candidate independently and remediate findings. | Security assessor and maintainer | Scoped report, findings, remediation, retest, and accepted residual risks. |
| PRIV-01 | Approve lawful basis, retention, processors, rights handling, and incident procedures. | Privacy/legal owner | Dated approval against `docs/privacy-impact-assessment.md`; conditions tracked. |
| OPS-01 | Run a representative staging service and gather operational evidence. | Operations owner | Revision and environment identity, load/latency, backup/restore, RPO/RTO, monitoring, alert test, and SLO decision. |
| UX-01 | Complete human keyboard, screen-reader, responsive, and user-flow acceptance. | Accessibility reviewer and product owner | Completed `docs/accessibility-and-performance.md` checklist with browser/device scope and findings. |
| REL-01 | Make the production release decision. | Named release owner | Completed `docs/release-acceptance.md` with evidence links, residual risks, decision, reviewer, and date. |

### Deferred by product decision

| ID | Target | Status | Re-entry conditions |
|---|---|---|---|
| AI-01 | Generate concept-related website links with an AI service. | Deferred. | Product owner selects provider/model; server-side key management, link grounding/validation, and quality review are defined. |

Do not implement AI link generation or request an API key until the product owner reopens this target.

## 3. Dependencies and parallel work

```text
RVCE-01 + DATA-01
       ├── RVCE-02 ── RVCE-04
       ├── RVCE-03
       └── APP-01 ── APP-02 + APP-04 + EVAL-01 ── APP-03

DEV-01 ── SEC-01 + PRIV-01 + OPS-01 + UX-01 ── REL-01
```

External scope and source authorization should be settled before academic conclusions are drawn. Independent security, privacy, operations, and accessibility work can proceed on separate paths once a stable candidate and the appropriate owners are available.

## 4. Resume points

1. **Release candidate.** When release work resumes, inspect the working tree, identify the intended candidate revision, and run the hosted Backend and ML checks, Security and container scans, and Release gates workflows for that revision. Attach the test, migration, build, audit, runtime, learning-quality, and restore evidence. [Deployment and release specification](../docs/deployment-and-release.md)
2. **Rebuilt images and staging.** Smoke-test the exact scanned images, including the OCR variant. Record image IDs, SBOMs, and disposition of the remaining advisories. Back up the intended staging database and apply Alembic through `0019_exam_paper_scopes` before starting the updated API. A database with undated questions requires `0017` or the pre-upgrade backup. A rollback across `0016` drops paper fingerprints, a rollback across `0015` drops question fingerprints, and a rollback across `0014` changes semester-plan scope. Record the staging revision, service, access-control, load, restore, and alert evidence. [Staging evidence record](../docs/staging-release-evidence.md)
3. **Academic scope and publication.** Obtain the RVCE-01 scope decision and DATA-01 source authorization and completeness records. Use fresh output directories for the existing review-packet exporters. Retain the decisions for all 207 catalog candidates, the two quarantined conflicts, and the branch mappings before publication. [Academic review protocol](../docs/academic-review-protocol.md)
4. **Parsing and mapping quality.** Use an authorized, de-identified corpus and independently annotated syllabus topics. Check omitted questions, marks fidelity, Part A/B classification, and missed matches. Record source-linked evidence, agreement metrics, and accepted thresholds for APP-01, APP-02, APP-04, and EVAL-01. [Evaluation plan](../docs/evaluation.md)
5. **Owner acceptance.** Record the independent security, privacy, operations, and accessibility decisions before the release owner makes a production decision. [Release acceptance](../docs/release-acceptance.md)

## 5. Change control

Use the [completion and acceptance register](../docs/remaining-targets.md) for the authoritative target status. When a target's state changes, update that register and its domain document with the evidence link. Record closure against the stated evidence and include the accountable owner and date for external decisions.

