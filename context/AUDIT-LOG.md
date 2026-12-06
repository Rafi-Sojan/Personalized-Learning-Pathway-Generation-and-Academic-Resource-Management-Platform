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

## Adding entries

Record the date, area, observed result, evidence link, and disposition. For a candidate check, include the source revision, image digest, or environment identifier in the linked evidence. Keep credentials, raw user documents, and personal data in their approved storage locations. Record sign-offs in the [completion register](../docs/remaining-targets.md) and [release acceptance record](../docs/release-acceptance.md).

## Application audit evidence

FastAPI emits request logs with request identifiers. Application services record durable audit events with bounded metadata in `audit_events`. Operators manage retention through `AUDIT_RETENTION_DAYS` and the purge utility. [Audit service](../backend/app/services/audit.py) [Retention utility](../scripts/purge_audit_events.py) [Data protection specification](../docs/data-protection.md)
