# Project Audit Log

**Handoff reference · Version 1.0 · 2026-12-06**

This log records material project findings, observed checks, and unresolved decisions for maintainers. The linked records hold the supporting evidence and approval history.

| Date | Area | Observation | Disposition and evidence |
|---|---|---|---|
| 2026-11-25 | Academic review evidence | The catalog export produced 207 candidate rows and two quarantined conflicts. A repeated export preserved the original worksheet checksum. | Reviewer decisions and approved branch mappings remain open. [Export verification](../docs/testing.md#221-review-packet-preservation-verification-added-2026-11-25) |
| 2026-12-06 | Parsing and marks | The MA211TC automatic import matched 62 of 66 printed identities and 28 of 66 marks. Four source-linked entries completed the 66-row pending archive, which contributed zero frequency evidence. | Remaining parser gaps and independent sampling are tracked in APP-02 and EVAL-01. [Evaluation plan](../docs/evaluation.md#6-supplied-layout-conformance-checks) |
| 2026-12-06 | Topic mapping | In the paired MA211TC sample, correct suggestions increased from 4 to 11 of 38 expected assignments. The v4 run showed zero incorrect suggestions, 23 missed suggestions on emitted rows, and four missing question rows. | Retain the sample as local development evidence and seek independent replication on representative authorized sources. [Paired topic comparison](../docs/evaluation.md#61-paired-ma211tc-topic-comparison) |
| 2026-12-06 | Integration and recovery | The disposable stack verified learner flow, worker processing, source access, protected metrics, and Redis fallback and recovery. A separate PostgreSQL drill verified a checksum-backed restore, and a separate OCR test exercised real Tesseract. | Representative staging, candidate image runtime checks, and operator evidence remain open. [Testing specification](../docs/testing.md) |
| 2026-12-06 | Dependencies and images | Updated React Router, Nginx, and OS packages. Python and npm reported zero advisories. All three rebuilt images cleared the gate for HIGH and CRITICAL findings with available fixes. The OCR image retained `CVE-2026-6653` for `libxml2`, rated CRITICAL by Trivy. | Record candidate scans, full reports, SBOMs, and the security owner's risk disposition. [Security audit](../docs/security-audit.md#2026-12-06-local-verification) |
| 2026-12-06 | RVCE archive pilot | Metadata-only copies were rejected. Unit, CIE/SEE, year, and source-page evidence passed local checks. Separate repeat and topic views used the same filters. The MA211TC packet matched 63 identities and 29 marks, and the five-topic shortlist hit 27 of 35 rankable rows. | Review remaining omissions and existing duplicate records, then compare matchers on authorized held-out papers. [Evaluation record](../docs/evaluation.md#62-ma211tc-archive-pilot) |
| 2026-12-06 | Pilot follow-up | MA211TC matched 32 printed marks with zero wrong values. Read-only audit found zero duplicate groups across one local PDF. The local MiniLM reranker reached 20 of 35 correct first choices on the lexical shortlist. The lexical baseline reached 23 of 35. | The learner matcher stays on v4. The mark review queue and an independently reviewed corpus remain open for broader acceptance. [Evaluation record](../docs/evaluation.md#63-mark-recovery-and-offline-matcher-comparison) |

## Adding entries

Record the date, area, observed result, evidence link, and disposition. For a candidate check, include the source revision, image digest, or environment identifier in the linked evidence. Keep credentials, raw user documents, and personal data in their approved storage locations. Record sign-offs in the [completion register](../docs/remaining-targets.md) and [release acceptance record](../docs/release-acceptance.md).

## Application audit evidence

FastAPI emits request logs with request identifiers. Application services record durable audit events with bounded metadata in `audit_events`. Operators manage retention through `AUDIT_RETENTION_DAYS` and the purge utility. [Audit service](../backend/app/services/audit.py) [Retention utility](../scripts/purge_audit_events.py) [Data protection specification](../docs/data-protection.md)
