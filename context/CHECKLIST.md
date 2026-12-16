# Verification and Acceptance Checklist

**Handoff reference · Version 1.8 · 2026-12-16**

Checked items record evidence observed in the local development pass. Open items require evidence for the named candidate or an accountable owner. [Completion and acceptance register](../docs/remaining-targets.md)

## MA211TC question archive

Use the [PYQ Heaven archive](https://pyqheaven.in/) and [Stats](https://pyqheaven.in/stats) as functional references. Use the RVCE syllabus and paper copies as the source of subject, unit, topic, and question evidence.

- [x] Replay MA211TC with 66 of 66 annotated identities, 47 exact marks and 19 blanks. Matcher v5 suggested 26 of 38 expected assignments with zero incorrect suggestions on this sample. [December evaluation](../docs/evaluation.md#611-ma211tc-source-comparison-on-2026-12-16)
- [x] Surface syllabus topic overflow before persisting an incomplete map or generating a roadmap from it. [Testing specification](../docs/testing.md#240-rvce-question-archive-pilot-added-2026-12-06)
- [x] Reject metadata-only re-exports with identical serialized PDF pages. Verify that separate papers with repeated wording remain distinct and keep their sources. [Ingestion specification](../docs/syllabus-and-paper-ingestion.md#4-historical-question-paper-processing)
- [x] Filter the archive and analytics by verified syllabus unit, year, and CIE or SEE. Both views use the same filter scope. [API specification](../docs/api-specification.md)
- [x] Show topic frequency and repeated wording separately. Trace each count to a reviewed question and its source paper when available. [Testing specification](../docs/testing.md#240-rvce-question-archive-pilot-added-2026-12-06)
- [x] Run the MA211TC workflow from syllabus upload through review, question frequency, and roadmap generation. The local API produced 42 concepts in five units and a persisted SEE plan. [Evaluation record](../docs/evaluation.md#62-ma211tc-archive-pilot)
- [x] Run a read-only duplicate audit on the local archive. It checked one retained PDF and found zero duplicate groups. Validate metadata-only copies and questionnaire review counts with a synthetic pre-migration database. [Operations runbook](../docs/operations.md#historical-paper-duplicate-review)
- [x] Compare a pretrained MiniLM cross-encoder with the lexical matcher on the MA211TC development sample. The existing ranking had 23 correct first choices in 35 eligible rows. MiniLM had 20 with the lexical shortlist and 19 across all topics. Keep the current matcher in production based on this comparison. [Evaluation record](../docs/evaluation.md#63-mark-recovery-and-offline-matcher-comparison)
- [x] Replay the three missing question transcriptions and 31 mark corrections in a disposable archive. All 66 annotated identities and marks were present, with zero pending rows contributing to frequency. [Evaluation record](../docs/evaluation.md#63-mark-recovery-and-offline-matcher-comparison)
- [ ] Review the 19 remaining mark gaps, inferred identities, prompt fidelity and 12 missed mappings against the source. Preserve the earlier correction worksheets as historical evidence.
- [ ] Compare retrieval and reranking on independently reviewed RVCE papers. Hold out whole papers and track retrieval coverage, incorrect suggestions, and abstention before changing the learner matcher. [Evaluation record](../docs/evaluation.md#63-mark-recovery-and-offline-matcher-comparison)

## Local evidence recorded

- [x] Implement paper branch, scheme and semester attributions, aligned archive filters and unit totals. Check isolation, account export, deletion and mobile editing. [API contract](../docs/api-specification.md)
- [x] Prepare the catalog coverage worksheet for 137 branch candidates and 70 first-year candidates. Check the quarantined conflict pair separately. [Academic protocol](../docs/academic-review-protocol.md)
- [x] Check prerequisite layers, minute conservation, course balancing and deadline diagnostics. [Scheduling evidence](../docs/course-roadmaps.md)
- [x] Pass 386 Python tests including native scoring, 43 Chromium scenarios, Ruff, mypy, migrations and bundle checks. [Verification record](../docs/testing.md#248-cross-module-verification-on-2026-12-16)

- [x] Establish the baseline on a different RVCE layout using the photographed HS251TA CIE-I paper. The original importer retained the PDF and produced zero usable complete rows from the ten printed questions. [Evaluation record](../docs/evaluation.md#64-photographed-hs251ta-cie-i-paper)
- [x] Retest the photographed HS251TA CIE-I table after cell-based OCR recovery. The isolated API recovered all ten identities and marks, kept all rows pending review, and flagged both reconstructed numbers. With OCR disabled the API returned a clear intake error before persistence. [Evaluation record](../docs/evaluation.md#65-photographed-table-recovery)
- [x] Replay all 561 downloaded PDFs with local OCR and record per-file outcomes. Exercise the matched AI253IA syllabus and SEE paper through the authenticated API, question review, unit frequency, and roadmap. [Corpus evaluation](../docs/evaluation.md#66-downloaded-rvce-corpus-replay)
- [x] Retest source-page preservation and photographed recovery on all 561 PDFs, visually disposition all 19 remaining zero-row PDFs, and exercise the manual intake for the 14 genuine question papers. [Corrective replay](../docs/evaluation.md#67-corpus-review-and-corrective-replay)
- [x] Transcribe all visible rows in the 14 earlier manual drafts and the additional `AI374TFB` scan. Verify the 180 pending rows and unchanged source bytes through the API, and rerun the full corpus with layout reconciliation. [Source review](../docs/evaluation.md#68-source-review-and-layout-reconciliation)
- [x] Disposition the 45 previously empty OCR pages, recover exam text or transcribe the final unreadable question page, and retain undated sources with null years. Verify that the same photographed question is counted once when it appears in separate PDFs. [Photographed-page follow-up](../docs/evaluation.md#69-photographed-pages-and-undated-papers)
- [ ] Compare 167 repeated printed locations across 108 papers with the originals, verify partial rows and resolve the two photographed tables that require manual entry. [Source replay](../docs/evaluation.md#612-corpus-replay-on-2026-12-16)
- [x] 166 Python tests, Ruff, mypy, and the release verifier passed. The two service-dependent cases were exercised separately. [Testing specification](../docs/testing.md)
- [x] The locked frontend build and 17 Chromium scenarios passed on Node `24.22.1` and npm `11.21.1`. [Testing specification](../docs/testing.md)
- [x] Separate disposable checks exercised SQLite and PostgreSQL migrations through `0015_exam_source_identity`, the document worker, real OCR, Redis fallback and recovery, protected metrics, and checksum-verified restore. [Testing specification](../docs/testing.md)
- [x] Python and npm advisory reports cleared after remediation. The standard backend, OCR, and frontend image scans passed the gate for HIGH and CRITICAL findings with available fixes. Full reports retain remaining findings. [Security audit](../docs/security-audit.md#2026-12-06-local-verification)

## Candidate and staging evidence

- [x] On December 16, run a disposable full stack, PostgreSQL recovery drill, OCR regression suite, readiness checks and local Trivy scans. Verify the isolated loopback staging workspace through Chromium. [Local evidence](../docs/staging-release-evidence.md#6-local-rehearsal-on-2026-12-16)

- [ ] Identify the candidate revision and image digests. Retain hosted Backend and ML checks, Security and container scans, and Release gates results. [Deployment and release](../docs/deployment-and-release.md)
- [ ] Smoke-test the exact rebuilt images in representative staging. Exercise worker and OCR, migrations, role and owner access, monitoring and alert delivery, load and latency, backup and restore, and the documented DAST assessment. [Staging evidence record](../docs/staging-release-evidence.md)
- [ ] Record disposition and retest evidence for applicable security findings, including the OCR image's `libxml2` finding, and complete the privacy/retention review. [Security acceptance](../docs/security-acceptance.md) [Privacy impact assessment](../docs/privacy-impact-assessment.md)

## Academic and learner acceptance

- [ ] Obtain the RVCE cohort, branch, scheme, and semester scope, along with source authorization. Review the 207 candidate rows, resolve two quarantined title conflicts, and approve applicable branch mappings. [Academic review protocol](../docs/academic-review-protocol.md)
- [ ] Measure syllabus units, question identities, Part A/B classification, printed marks, mapping, frequency, and roadmap usefulness on authorized, independently reviewed sources. Record the annotation and reviewer decisions. [Evaluation plan](../docs/evaluation.md)
- [ ] Record manual keyboard, screen-reader, responsive, and learner-flow acceptance. [Accessibility and performance](../docs/accessibility-and-performance.md)
- [ ] Have the named release owner record the production decision, evidence, and accepted risks. [Release acceptance record](../docs/release-acceptance.md)
