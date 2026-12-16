# Project Completion and Acceptance Register

**Document ID:** ILR-REG-001  
**Version:** 1.25
**Status:** Development implementation present; candidate and external acceptance actions open
**Owner:** Project maintainer  
**Last reviewed:** 2026-12-16
**Authority:** This register is the consolidated source for outstanding project targets. Requirement-level detail remains in `requirements-traceability.md`; approval evidence is recorded in `release-acceptance.md` and the referenced domain records.

## 1. Purpose

This register distinguishes repository implementation work from decisions and evidence that must come from RVCE academic reviewers, authorized data owners, independent assessors, or a deployed staging environment. An automated repository check does not close an external acceptance action. No target below is treated as accepted without the stated evidence.

## 2. Completion status

| ID | Target | Status | Accountable role | Required evidence and closure condition |
|---|---|---|---|---|
| DEV-01 | Verify the complete platform on a release candidate | Local checks recorded, hosted candidate pending | Project maintainer | See [testing](testing.md#248-cross-module-verification-on-2026-12-16) and [isolated staging](staging-release-evidence.md). Retain hosted CI, security and Release gates evidence for the selected commit before release. |
| APP-01 | Validate syllabus-to-concept-map extraction against the selected RVCE syllabus formats and review topic quality | Open; parser provenance hardened, academic validation pending | Project maintainer and RVCE academic reviewer | Course scoping, stable unit/parent-aware identity, repeated-heading continuity, inline/split UNIT-MODULE-CHAPTER reconstruction, hierarchy, page provenance, review gating, non-topic exclusion, fail-closed extraction, and an authenticated source-linked review-packet exporter are implemented. Packets require a new empty target directory and refuse to overwrite or mix reviewer evidence. One supplied `AI253IA` layout check yielded 106 clean teaching nodes, but expected-topic annotations, precision/recall, source-page review, and documented academic decisions are still required. |
| APP-02 | Validate historical question parsing and topic-frequency attribution across authorized RVCE past-paper layouts | Open; parser and abstention hardened, corpus evaluation pending | Project maintainer and learning-quality reviewer | One supplied packet yielded 64 clean question rows with the expected 19/45 quiz/main and 32/32 CIE/SEE splits. The parser now preserves cross-page starts/assessment state, keeps a repeated same-paper CIE/SEE masthead from truncating an open continuation while keeping a different CIE ordinal as a boundary, filters repeated decorations, and fails closed on extraction limits; the v3 matcher records ranked evidence and abstains on low-margin or distinct-exact multi-topic prompts. The authenticated review-packet exporter includes paper/page/Part/matcher provenance with blank decisions and requires an empty target directory. Authorization, OCR/layout breadth, row-level human review, topic-mapping agreement, and a multi-year frequency baseline remain required. |
| APP-03 | Filter archive and frequency by paper branch, scheme and semester | Implemented and tested locally | Project maintainer and RVCE data owner | Revision `0019` supports multiple attributions with a physical evidence page. Existing papers remain unassigned until reviewed. Confirm applicability on approved real sources. |
| APP-04 | Validate course-profile workload extraction and course/semester roadmap usefulness across representative RVCE course types | Engineering implementation complete; academic validation open | Project maintainer and RVCE academic/learning-quality reviewers | Source/evidence-linked active-roadmap worksheet, reviewed profile annotations for aliases, L:T:P, L/T/P/EL, unit order/hours and assessment scope; schedule review across theory, numerical, lab, programming, project, CAD, language, HSS, and practice courses; workload error, feasibility, usefulness, and reviewer acceptance thresholds with documented decisions |
| AI-01 | Add AI-generated website links to concepts | Deferred by product decision | Product owner and project maintainer | Select provider and model, configure a server-side API key, define trusted-link validation/grounding, and record quality review before implementation |
| RVCE-01 | Select the target admission cohort, branch set, scheme year, and semester scope | Open; external decision | RVCE academic owner | Signed scope record naming cohort, branches, scheme, and semesters |
| RVCE-02 | Review 207 extracted candidate rows for identity, title, credit interpretation, semester, and source-page accuracy | Open; academic review packet prepared | RVCE academic owner | Row-level decisions with reviewer, date, outcome, and source reference; approved rows imported only after review. The blank-decision packet is generated with `scripts/export_rvce_review_packet.py` in a new output directory, and cannot overwrite a completed worksheet. |
| RVCE-03 | Reconcile two quarantined same-identity/different-title conflicts | Open; conflict worksheet prepared | RVCE academic owner | Recorded decision for each conflict, authoritative source page, and updated validated data. The separate conflict worksheet does not choose a title. |
| RVCE-04 | Map `BE-UNMAPPED` first-year rows to every applicable selected branch and confirm catalog coverage | Open; depends on RVCE-01/02 | RVCE academic owner | Approved branch mappings and a coverage report against the signed scope, with unresolved rows listed |
| DATA-01 | Confirm lawful access and completeness of the syllabus source set for the chosen RVCE scope | Open; external source confirmation | RVCE data owner | Source authorization or provenance note and signed completeness statement; inventory alone is not proof of institutional completeness |
| EVAL-01 | Provide a licensed or otherwise authorized, de-identified historical-question corpus and establish an evaluation baseline | Open; computed synthetic regression gate exists, data-owner action remains | Data owner and learning-quality reviewer | Corpus license/authorization record, version and de-identification statement, benchmark report, metric thresholds, calibration/abstention review, and reviewer decision. The eight synthetic CI cases do not satisfy this evidence. |
| SEC-01 | Complete independent security assessment of the deployed release candidate and remediate findings | Open; independent assessment | Security assessor and project maintainer | Assessment report with scope, severity, evidence, remediation, retest, and residual-risk acceptance |
| PRIV-01 | Approve privacy impact assessment, lawful basis, retention schedule, processors, rights handling, and incident procedures | Open; legal/data-owner approval | Privacy or legal owner | Dated approval against `privacy-impact-assessment.md`; any conditions tracked to closure |
| OPS-01 | Deploy a representative staging environment and collect load, latency, backup/restore, RPO/RTO, monitoring, and alert-routing evidence | Open; infrastructure dependent, evidence template prepared | Operations owner | Staging identifier and revision, retained workflow/run reports, measured results, backup restore evidence, alert test, SLO decision, and completed `staging-release-evidence.md` record |
| UX-01 | Complete manual keyboard, screen-reader, responsive, and user-flow acceptance | Open; human review | Accessibility reviewer and product owner | Completed checklist in `accessibility-and-performance.md`, browser/device scope, findings, and disposition |
| REL-01 | Review the complete evidence package and authorize, reject, or defer production release | Open; release decision | Named release owner | Completed `release-acceptance.md` with each gate evidence link, accepted residual risks, decision, reviewer, and date |

## 3. Repository verification procedure

The 2026-12-16 baseline supersedes earlier development counts. See the [current verification results](testing.md#248-cross-module-verification-on-2026-12-16), [MA211TC evaluation and corpus replay](evaluation.md#611-ma211tc-source-comparison-on-2026-12-16) and [local deployment evidence](staging-release-evidence.md#6-local-rehearsal-on-2026-12-16). The operator requested local verification only. The pilot still needs source review, independent annotations, a held-out evaluation and an authorized publication decision.

### Earlier verification history

The isolated CPython and pinned Node/npm runtimes support local verification. The 2026-12-06 runs passed 166 default Python tests, 17 Chromium scenarios, the production build, lint, types, and release invariants. Local WSL Podman runs passed the real OCR smoke test, PostgreSQL/Redis connectivity, PostgreSQL migration and checksum-verified restore, and the integrated frontend/API/worker flow. The disposable stack demonstrated Redis fallback/recovery, protected metrics, and 100 fully ready requests at 64.69 ms p95. Prometheus rule evaluation passed against synthetic queue metrics. Prior runs verified SQLite migrations and dependency audits. The full release-candidate workflow, representative staging deployment, and accountable owner evidence remain open.

After dependency and base-image remediation, the local Python and npm audits reported zero advisories. The three rebuilt images passed the HIGH/CRITICAL gate for findings with available fixes. The [security audit](security-audit.md#2026-12-06-local-verification) records the remaining backend and OCR findings. The rebuilt images still require candidate runtime evidence, and security risk disposition is part of release acceptance.

For APP-02, the December upload reproduced the 64-row 21CS45 baseline and recovered 62 of 66 annotated MA211TC identities automatically. The archive supports corrections and source-linked entry of omitted rows. Four manual entries produced all 66 expected identities in the isolated pending archive. The December 11 replay recovered 63 of 66 identities and 34 exact marks. Three missing rows, 29 blank marks on matched rows, prompt fidelity, and multi-paper acceptance remain open. [Corpus comparison](evaluation.md#610-repository-sweep-and-source-replay)

The MA211TC marks annotation measures a separate coverage gap. The API matched 28 of 66 printed marks with no incorrect values among emitted marks. Thirty-four extracted rows held blank marks and four entire rows were missing. A broader corpus, prompt fidelity review, and reviewer decisions are still required. See `testing.md` §2.36.

Paired MA211TC topic evaluation matched 11 of 38 expected assignments in a 39-question engineering sample. Four annotated rows were missing upstream and 23 recognized rows still lacked the expected suggestion. APP-01, APP-02, and EVAL-01 still require a reviewed syllabus inventory, representative annotated papers, and independent agreement and acceptance decisions. See `evaluation.md` §6.1.

Run the workflow named **Release gates** on a release candidate or push a version tag. It performs Python tests and quality checks, RVCE source validation, controlled-artifact verification, frontend build and browser acceptance, native scoring-engine tests, dependency audit, container runtime smoke checks, a bounded readiness load check, and database backup/restore verification. Retain the workflow URL and artifacts in the release acceptance record.

For local review, run `make release-environment` first, then run `scripts/verify_release.py`, `scripts/validate_rvce_courses.py database/rvce_course_candidates.json`, the backend/ML test commands in `docs/testing.md`, `npm ci && npm run build && npm run test:e2e` from `frontend`, and the CMake/CTest commands in `scoring-engine/README.md`. Local checks do not substitute for the external evidence in Section 2.

## 4. Change control

When a target closes, update its status and evidence reference here, update the relevant detailed record, and preserve the approval artifact in the controlled release evidence store. Do not commit credentials, personal data, licensed exam material, assessment exploit details, or production backups. Record blockers as a named dependency and owner role; do not represent a blocked external action as completed repository work.

## 5. Related controlled documents

- `requirements-traceability.md` — requirement coverage and implementation status.
- `implementation-record.md` — RVCE extraction, import, academic review, and enrollment procedure.
- `release-acceptance.md` — candidate-specific production approval record.
- `operational-readiness.md` — deployment and operational evidence.
- `security-acceptance.md` — independent security assessment.
- `privacy-impact-assessment.md` — personal-data processing and approval.
- `accessibility-and-performance.md` — manual and automated frontend acceptance.
- `evaluation.md` — learning-quality metrics and benchmark requirements.
