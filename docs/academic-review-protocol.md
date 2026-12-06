# Academic Review Protocol

**Document ID:** ILR-ACR-001  
**Version:** 1.6  
**Status:** Review procedure; external academic decisions remain required  
**Last reviewed:** 2026-12-06

## 1. Purpose and decision boundary

This protocol turns the platform's source-linked outputs into an auditable review process for RVCE course catalog, syllabus extraction, historical question parsing, concept mapping, and roadmap suitability. It does not grant authority to the software, an uploader, a learner, or an automated matcher. Only the appropriate authorized academic reviewer may make a decision.

The review packet is private working material. It can contain syllabus excerpts and historical-question prompts, so it must not be committed, uploaded to an unapproved service, or redistributed outside the authorized review process. `review-packets/` is ignored by Git.

## 2. Required inputs and roles

| Review area | Required input | Accountable reviewer | Output decision |
|---|---|---|---|
| RVCE catalog | Authorized source PDFs, source scope, candidate/conflict packet | RVCE academic owner | Approve, correct, defer, or reject each catalog row/conflict |
| Syllabus and concepts | Stored course syllabus, source pages, parsed records, concept hierarchy | Subject-matter reviewer | Verify, correct, defer, or reject each source-backed record/concept |
| Historical questions and mappings | Authorized question paper PDFs, parser rows, page coordinates, matcher evidence | Subject-matter reviewer or authorized instructor | Verify/reject parsing and set or clear a concept mapping |
| Roadmap workload and ordering | Reviewed syllabus profile, generated plan, source/evidence coordinates, capacity assumptions | Academic and learning-quality reviewers | Accept, correct, or reject the reviewed scheduling assumptions/items |

An RVCE scope decision and source authorization are prerequisites for acceptance claims. Reviewers must record their name, date, decision, source reference, and rationale. A blank field means **not reviewed**, not approved.

## 3. Packet generation

### 3.1 Catalog packet

Generate the source catalog worksheets without any application credentials:

```bash
python scripts/export_rvce_review_packet.py --output-dir review-packets/catalog-2026-11-25
```

The command validates the candidate input before creating `rvce-course-review.csv` and `rvce-course-conflicts-review.csv`. The 207 candidate rows and two conflicts stay pending until their decisions are completed and validated through the catalog workflow. Use a unique, empty output directory for every export: the exporter rejects both its own existing filenames and any unrelated pre-existing entry, so a new packet cannot be mixed with prior evidence. Archive or retain a completed packet according to the approved evidence process rather than exporting over it.

### 3.2 Course evidence packet

With the API running and an authenticated user who can access the owned course, set the short-lived bearer token only in the local environment and run:

```powershell
$env:ILR_REVIEW_API_TOKEN = '<short-lived bearer token>'
python scripts/export_academic_review_packet.py --course-id '<course-id>' --output-dir review-packets/<course-id>-2026-11-25
Remove-Item Env:ILR_REVIEW_API_TOKEN
```

The exporter issues only authenticated `GET` requests and produces four blank-decision CSV worksheets plus a manifest. `--output-dir` is required and must identify a new, empty directory. The exporter refuses both a pre-existing worksheet/manifest and any unrelated entry already present in the target directory. A write failure removes only the newly created partial output from that invocation; it never deletes a pre-existing review artifact:

| Worksheet | Source evidence carried into the row | Reviewer action |
|---|---|---|
| `syllabus-record-review.csv` | Resource ID/filename, page, extracted text, normalized text, unit, parent, confidence, current state | Compare with the source page; decide record validity and correction needs |
| `concept-review.csv` | Unit/order/page, parent, estimated workload, accepted/suggested prerequisites, current state | Check concept coverage, hierarchy, order, workload, and prerequisite suggestions |
| `question-review.csv` | Paper/document/resource/page, printed Part/number/subpart, prompt, marks, matcher evidence, current state | Confirm Part A/quiz or Part B/main classification, question extraction, and mapping decision |
| `roadmap-review.csv` | Plan mode/capacity, activity, source page, assessment scope, evidence question IDs, rationale | Check unit order, scope exclusions, workload feasibility, and pedagogical suitability |

The command requires `ILR_REVIEW_API_TOKEN`; it never accepts a token as an argument and never performs mutation requests. Delete the generated packet after it enters the approved evidence store under the applicable retention policy.

## 4. Review method and acceptance evidence

1. Record the source scope, document checksum/version, course identity, reviewer, and date before evaluating rows.
2. Review every catalog conflict and the defined representative sample for each selected course type. For corpus claims, sample selection, inclusion/exclusion, and every correction must be recorded.
3. For syllabus rows, verify topic inclusion, unit assignment, source page, parent/child structure, and non-teaching exclusions. Record false positive, false negative, page, and hierarchy outcomes so precision/recall can be calculated from human annotations.
4. For question rows, verify page, question number, Part, marks, assessment, and main/quiz classification before reviewing a concept association. An abstention or unmapped decision is valid and must not be forced into a topic.
5. For roadmap rows, compare the plan against verified concepts, reviewed workload profile, assessment mode, capacity, unavailable days, and unit/dependency order. Record feasibility and usefulness separately.
6. Calculate and retain the agreed metrics: extraction precision/recall, Part A/B agreement, question-row precision/recall, mapping agreement, abstention behavior, multi-year frequency reconciliation, workload error, feasibility, and reviewer acceptance. Thresholds require reviewer approval; the repository's synthetic regression thresholds do not substitute for them.
7. Submit approved corrections through the authenticated application review endpoints. Retain the completed packet or approved evidence-store equivalent, a metric report, and the reviewer decision with the release record.

For a question correction, open the retained PDF from the archive and compare the printed row. In **Review extracted question** or **Review again**, correct the question text and source fields before confirming the evidence type and topic. Leave marks blank when the paper does not establish them. A prompt change requires a new topic selection if the reviewer wants the row counted under a concept. Save an uncertain entry as rejected in the archive or keep it pending while preparing the evidence record.

For a missed printed row, open **Question archive → Add a missing question**, select the paper, and compare its PDF page before entering the printed number, optional Part and subpart, assessment, evidence type, text, and any documented marks. Submit it for review. Check the adjacent extracted rows for accidentally joined text. Record the omission against the automatic extractor in the review evidence even when the corrected archive contains the row.

Annotate the printed marks as a field on the independently identified question row. Report exact marks, wrong values, missing values, and missing question identities so that low extraction coverage remains visible alongside value accuracy. See `evaluation.md` §6 for the checksum-bound annotation format.

For topic review, pair the paper checksum with the authorized syllabus checksum and course code. Identify the expected concept by its printed name and unit, and add its parent when required to distinguish repeated labels. Record a deliberate abstention explicitly. Review missing question rows and unrecognized syllabus topics separately from matcher errors. The paired evaluation command and report fields are defined in `evaluation.md` §6.1.

## 5. Non-negotiable safeguards

- A topic-frequency result is authoritative only for verified main questions mapped to verified concepts in the current syllabus version. Quiz counts remain separate.
- A printed course-code mismatch, unavailable source, unknown Part structure, weak/ambiguous matcher result, or unresolved source conflict must remain pending or be rejected; do not infer a favorable result.
- Review a roadmap only after the relevant syllabus profile is verified. A generated schedule is deterministic engineering output, not proof of pedagogical efficacy.
- AI resource-link generation remains deferred. This protocol does not authorize a provider, API key, web retrieval, automatic link publication, or external data sharing.

Related evidence and boundaries are recorded in `docs/evaluation.md`, `docs/syllabus-and-paper-ingestion.md`, `docs/rvce-catalog.md`, `docs/remaining-targets.md`, and `docs/release-acceptance.md`.
