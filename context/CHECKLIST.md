# Verification and Acceptance Checklist

**Handoff reference · Version 1.0 · 2026-12-06**

Checked items record evidence observed in the local development pass. Open items require evidence for the named candidate or an accountable owner. [Completion and acceptance register](../docs/remaining-targets.md)

## Local evidence recorded

- [x] 166 Python tests, Ruff, mypy, and the release verifier passed. The two service-dependent cases were exercised separately. [Testing specification](../docs/testing.md)
- [x] The locked frontend build and 17 Chromium scenarios passed on Node `24.22.1` and npm `11.21.1`. [Testing specification](../docs/testing.md)
- [x] Separate disposable checks exercised SQLite and PostgreSQL migrations through `0015_exam_source_identity`, the document worker, real OCR, Redis fallback and recovery, protected metrics, and checksum-verified restore. [Testing specification](../docs/testing.md)
- [x] Python and npm advisory reports cleared after remediation. The standard backend, OCR, and frontend image scans passed the gate for HIGH and CRITICAL findings with available fixes. Full reports retain remaining findings. [Security audit](../docs/security-audit.md#2026-12-06-local-verification)

## Candidate and staging evidence

- [ ] Identify the candidate revision and image digests. Retain hosted Backend and ML checks, Security and container scans, and Release gates results. [Deployment and release](../docs/deployment-and-release.md)
- [ ] Smoke-test the exact rebuilt images in representative staging. Exercise worker and OCR, migrations, role and owner access, monitoring and alert delivery, load and latency, backup and restore, and the documented DAST assessment. [Staging evidence record](../docs/staging-release-evidence.md)
- [ ] Record disposition and retest evidence for applicable security findings, including the OCR image's `libxml2` finding, and complete the privacy/retention review. [Security acceptance](../docs/security-acceptance.md) [Privacy impact assessment](../docs/privacy-impact-assessment.md)

## Academic and learner acceptance

- [ ] Obtain the RVCE cohort, branch, scheme, and semester scope, along with source authorization. Review the 207 candidate rows, resolve two quarantined title conflicts, and approve applicable branch mappings. [Academic review protocol](../docs/academic-review-protocol.md)
- [ ] Measure syllabus units, question identities, Part A/B classification, printed marks, mapping, frequency, and roadmap usefulness on authorized, independently reviewed sources. Record the annotation and reviewer decisions. [Evaluation plan](../docs/evaluation.md)
- [ ] Record manual keyboard, screen-reader, responsive, and learner-flow acceptance. [Accessibility and performance](../docs/accessibility-and-performance.md)
- [ ] Have the named release owner record the production decision, evidence, and accepted risks. [Release acceptance record](../docs/release-acceptance.md)
