# Evaluation and Acceptance Plan

**Document ID:** ILR-EVAL-001
**Version:** 2.20
**Status:** Implementation-complete development baseline
**Last reviewed:** 2026-12-16

## 1. Learning quality

| Area | Measures | Evidence required |
|---|---|---|
| Concept mapping | Precision, recall, F1, human validation | Labeled syllabus/concept set and review protocol |
| Prerequisite graph | Cycle rate, ordering correctness, expert agreement | Curated dependency benchmark |
| Course-profile quality | Alias/category/L:T:P/L-T-P-EL/unit-hour/scope extraction precision, reviewer correction rate | Representative annotated RVCE syllabus tables across course types |
| Roadmap quality | Completion rate, workload/time-estimation error, deadline feasibility, unit-order correctness, activity-type fit, semester balance, learner/instructor usefulness | De-identified learner sessions, source profiles, expected schedules, and reviewer outcomes |
| Ranking quality | Hit rate, NDCG, instructor agreement | Instructor-selected relevance set |
| Adaptation | Mastery change after completed sessions, time-allocation change, and false-completion/reopen rate | Before/after learner state and session analysis |

## 2. Product acceptance

Acceptance requires authenticated route coverage, ownership isolation, upload validation, migration verification, frontend production build, ML unit tests, native scorer tests, historical-question import checks, role checks, privacy workflows, and documented operational procedures. Security, privacy, accessibility, and performance acceptance still require release-owner approval and environment-specific evidence before production deployment.

## 3. Evaluation controls

Evaluation data must be versioned, de-identified where possible, and separated from production learner records. Metrics must be reported with dataset scope, baseline comparison, confidence or error bounds where meaningful, and known limitations. A model or heuristic change requires a before/after comparison and rollback decision.

## 4. Reproducible benchmark harness

Binary-relevance NDCG credits each relevant concept once. A repeated recommendation still consumes a rank position. Hit rate and NDCG return zero for a nonpositive cutoff. Chronological evaluation ignores fractional year values, and the command-line gate rejects non-finite minimums and non-finite scores for a required metric.

`python scripts/evaluate_learning.py <benchmark.json>` evaluates a JSON array of cases. Each case may contain `mapping`, `concept_matching`, `roadmap`, `ranking`, and `historical_ranking` sections. A `concept_matching` case supplies raw prompt text, candidate concept records, expected concept IDs (or `null` for required abstention), and an optional expected status. The harness invokes the matcher itself; it does not trust a pre-filled prediction.

Reported matcher measures are exact accuracy, accepted-match precision, mapped-case recall/F1, coverage, abstention accuracy, status accuracy, and mean reciprocal rank. The release gate requires matcher precision, F1, and abstention accuracy of at least `0.90` on the source-controlled regression fixture, in addition to the existing mapping F1 and ranking NDCG gates. Coverage is reported but not thresholded so CI does not reward unsafe forced matching.

The original eight matcher cases test specificity, generic labels, derived acronyms, two-topic ambiguity, no-evidence abstention, hierarchy context, same-name ambiguity, and OCR/spelling damage. The nine-case fixture additionally requires abstention when a comparison contains two distinct exact syllabus phrases with a narrow score margin. The frozen gate also passes under matcher v4. EVAL-01 requires an authorized, versioned, de-identified, academically annotated corpus and accepted thresholds.

## 5. Chronological historical-frequency evaluation

`ml.evaluation.chronological_ranking.evaluate_chronological_frequency` uses an expanding-window evaluation. For each held-out year it ranks concepts using only verified historical records from earlier years, then reports Hit Rate@K and NDCG@K against topics occurring in the held-out year. Unmapped rows and invalid years are ignored. The result includes per-year metrics and macro means, making temporal leakage visible. This offline evaluator is a metric utility; it does not claim predictive validity without a representative, academically reviewed multi-year paper archive.

## 6. Supplied-layout conformance checks

The 2026-11-07 implementation pass used two supplied PDFs as read-only layout checks. The combined 20-page CIE/scheme/SEE packet declares `21CS45`, yielded 64 questions (19 quiz and 45 main; 32 CIE/test and 32 SEE), and contributed no scheme/solution prompts. The selected `AI253IA` section of the separate supplied 96-page AI/ML scheme yielded 106 concepts (19 roots and 87 children) and no outcome, lab, rubric, or marks-distribution concepts. These files represent different courses and are intentionally rejected if an operator attempts to combine them under one course record.

The 2026-11-25 rerun reproduced the 64 and 106 counts. The printed CIE III solution masthead on PDF page 15 starts a solution segment through page 18. The question parser now excludes all four pages. The MA211TC section of the supplied first-year syllabus book has five nine-hour units on PDF page 17 (printed page 11). Visual review confirmed the unit labels and hours, and extraction produced 42 candidate concepts across the five units.

For the supplied five-page MA211TC CIE/SEE packet, page-by-page visual inspection established 66 expected question and subpart rows, including 26 Part A items and 40 Part B items. A row counted as an exact match when its PDF start page, printed Part, number/subpart, and CIE/SEE assessment agreed. Matching used a multiset so duplicate outputs counted against precision. The expected count by PDF page is 12, 13, 15, 14, and 12.

| Extraction mode | Rows emitted | Exact matches | Identity precision | Identity recall |
| --- | ---: | ---: | ---: | ---: |
| Plain text baseline | 24 | 19 | 79.2% | 28.8% |
| Original layout experiment | 56 | 50 | 89.3% | 75.8% |
| Layout selected by the API on 2026-11-25 | 61 | 61 | 100.0% | 92.4% |
| Layout selected by the API on 2026-12-06 | 62 | 62 | 100.0% | 93.9% |

The December layout recovers 10, 11, 15, 14, and 12 identities by PDF page. It restores a printed subpart whose label appeared after its prompt in the text layer. The marks column and the next sibling label corroborate the row boundary. Visual review of the two affected pages confirmed four remaining omissions. Three printed labels are absent from the text layer and one is misread. The identity metric covers the page, Part, question label, and assessment. Equations and prompt boundaries around omitted rows still require source comparison.

Visual annotation of all 66 marks on this packet established a marks baseline for the parser. Matching uses the same printed identity and requires an unambiguous extracted row. The updated parser records an aligned marks triplet on a same-page continuation in SEE tables. It leaves a value blank when two or more supported triplets compete within the row. The isolated API produced the following results.

| Layout parser | Exact marks | Incorrect values | Extracted row with blank marks | Missing question row |
| --- | ---: | ---: | ---: | ---: |
| Before continuation support | 17 | 0 | 45 | 4 |
| With SEE continuation support | 28 | 0 | 34 | 4 |

Exact coverage is 28 of 66 overall, including 18 of 29 SEE marks and 10 of 37 CIE marks. Uneven OCR positions and incomplete columns still leave questions without marks. The parser also excluded the marks-distribution footer from the last prompt on page 5. These checks cover printed marks and that footer boundary on one packet. Full prompt fidelity and broader academic acceptance require additional source review.

In an isolated API run, four source-linked transcriptions brought the pending archive to 66 exact identities. All 66 rows remained pending and the frequency endpoint returned zero. Two simultaneous submissions of the same printed location returned one creation and one conflict. The 21CS45 control upload still returned 64 rows and excluded the solution segment on pages 15–18. The manually supplemented result measures archival coverage on this packet. Automatic extraction metrics use only parser output.

Run `python scripts/evaluate_exam_layout.py <paper.pdf> <annotations.json>` on an authorized local copy. The annotation file contains the lowercase `paper_sha256` and a `questions` array. Each row records `source_page` (the one-based PDF page), `paper_part`, `question_number`, optional `subpart`, and `assessment_type` (`test` or `see`). Include every printed row independently of parser output, including omissions. To evaluate marks, include a numeric `marks` value or use explicit `null` when the printed mark is blank. Omit the field when it has not been reviewed. Rows annotated for marks require unique printed identities. The optional marks output reports exact marks, correct blanks, wrong values, missing values on matched rows, missing rows, and duplicate identities. Keep source PDFs and annotation files in the approved private evidence location.

A private upload-and-review check compared four MA211TC source-linked questions with three deliberately selected syllabus concepts. Automatic matching accepted the annotated concept for one question and abstained on three. The frequency endpoint returned zero while the rows were pending. Four simulated review decisions produced one quiz, three mapped main questions, and one main question under the SEE filter. The four-question check covers the API handoff and review rules. APP-01, APP-02, and EVAL-01 still require a representative authorized corpus, prompt and marks annotations, topic-mapping agreement, multi-year frequency evaluation, and reviewer approval.

### 6.1 Paired MA211TC topic comparison

An engineering review annotated 39 printed rows across all five units. The expectations were 38 single-topic assignments and one abstention. Both runs used the same 42 candidates extracted from syllabus PDF page 17 and the same question text selected by the PDF importer. Four annotated rows were missing from the question parser, so the matcher could only evaluate the other 35.

| Matcher | Correct suggestions | Incorrect suggestions | Missed suggestions on emitted rows | Correct abstentions | Missing question rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| `rvce-hybrid-lexical-v3` | 4 | 3 | 27 | 1 | 4 |
| `rvce-hybrid-lexical-v4` | 11 | 0 | 23 | 1 | 4 |

The v4 run matched 11 of 38 expected topic assignments end to end. All 11 emitted suggestions in the annotated sample were correct. The main change uses multiword phrases within printed syllabus labels, including method names and material before explanatory qualifiers. It distinguishes specific radius and circle of curvature labels from the broader Curvature node. An isolated API run reproduced the v4 results after simulating verification of the 42 candidate concepts. Every imported question remained pending and frequency returned zero.

The annotated sample guided development. It requires independent replication on a representative corpus before an academic accuracy claim or threshold is adopted.

For a paired source run, add `--syllabus <syllabus.pdf>` to the layout evaluator. Provide `course_code` and `syllabus_sha256` in the same private annotation JSON. On a reviewed question, set `expected_topic` to an object with the printed topic `name`, `unit_label`, and optional `parent_label`, or set it to `null` for intended abstention. Require a parent label when a topic name repeats within a unit. Omit the field for cases outside the topic evaluation. The report distinguishes missing or duplicate questions, missing or ambiguous syllabus topics, and matcher outcomes. End-to-end recall includes missing question rows and unavailable expected topics.

### 6.2 MA211TC archive pilot

The same checksum-bound supplied packet and marks annotation were evaluated after the parser change. The positional layout matched 63 of 66 annotated printed question identities, up from 62. It matched 29 of 66 printed marks, up from 28, with zero incorrect marks in this run. Three identities and 34 marks on emitted rows remain unresolved. The selected extraction produced 34 CIE and 29 SEE rows, or 26 Part A quiz and 37 Part B main rows.

On the same 39-row topic sample, v4 matched 12 of 38 expected assignments, up from 11 after recovering one printed question. There were zero incorrect suggestions, 23 missed suggestions on emitted rows, and one correct abstention. The existing matcher's first five candidates contained the expected topic for 27 of 35 rows with a present question and unique expected concept. The end-to-end shortlist recall was 27 of 38. These measures distinguish questions with the right candidate already available to a reranker from gaps that require better retrieval or extraction. An independent comparison on authorized held-out papers remains open.

The isolated API processed the supplied syllabus book into 42 topics across five units. Simulated review of selected source rows demonstrated Unit II filtering by CIE and SEE, original PDF and page provenance, and persistence of a 186-session SEE plan with 180 minutes per day and a 70-day horizon. Pending questions contributed zero frequency before review. The run records engineering evidence for the supplied packet. Independent academic review and other RVCE layouts remain part of APP-01, APP-02, APP-04, and EVAL-01 acceptance.

### 6.3 Mark recovery and offline matcher comparison

The layout parser now uses a lone marks cell when an explicit CIE question label anchors the row and established column positions separate M from BT. In SEE, a complete mark attached to the question start can corroborate additional same-page copies of that value. Competing values still leave the field unresolved. Against the same 66 MA211TC annotations, correct marks increased from 29 to 32 with zero incorrect marks. Identity coverage stayed at 63 of 66. The remaining three missing rows are page 1 Part B questions 1 and 4 and page 2 Part B question 5. Another 31 emitted rows have missing marks.

The mark review export preserves the original PDF SHA-256, physical page, printed question identity, annotated and extracted marks, and a blank reviewer decision. Run `scripts/evaluate_exam_layout.py PAPER ANNOTATION --mark-review-output NEW_JSON` with the checksum-bound marks annotation. The report is created only at a new path. Store the report with the authorized review evidence.

A disposable API replay entered the three source-linked transcriptions and applied the 31 mark corrections from the annotation. All 66 printed identities and marks matched after replay. All records remained pending review and frequency returned zero. This result validates the correction workflow. Automatic extraction retains the 63-identity and 32-mark baseline until further changes are verified.

The offline comparison used `cross-encoder/ms-marco-MiniLM-L6-v2` at revision `ce0834f22110de6d9222af7a7a03628121708969`, with its quantized AVX2 ONNX export and tokenizer. The model SHA-256 was `c80a8b34256ea453093d612e3ac48d3d965a0c0a48c7906709af8b8e28461bf9`, and the tokenizer SHA-256 was `d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66`. Inputs were the question prompt and each syllabus topic's name and parent. Scoring ran locally with ONNX Runtime 1.32.0 and Tokenizers 0.23.3. [Model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2) [Pinned ONNX export](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/blob/ce0834f22110de6d9222af7a7a03628121708969/onnx/model_quint8_avx2.onnx)

| Ranking on the 35 eligible development rows | Correct first choices | Expected topic in first five |
|---|---:|---:|
| Current lexical ranking | 23 | 27 |
| MiniLM reordering the lexical shortlist | 20 | 27 |
| MiniLM scoring all 42 syllabus topics | 19 | 24 |

These are forced ranking choices on rows with one parsed question and one annotated concept. The application's current decision policy accepted 12 correct suggestions and zero incorrect suggestions among the 38 expected assignments in the earlier end-to-end comparison. The model experiment did not calibrate a confidence or abstention threshold. Retain the current application matcher and evaluate on independently reviewed papers before reconsidering deployment.

To reproduce the optional comparison, install `onnxruntime` and `tokenizers` in a separate evaluation environment with the normal repository dependencies. Place the pinned export as `model.onnx` and the corresponding `tokenizer.json` in a local directory. Run `scripts/evaluate_exam_layout.py PAPER TOPIC_ANNOTATION --syllabus SYLLABUS --reranker-dir MODEL_DIRECTORY`. The evaluator records both artifact hashes. Documents and private annotation files stay local.

### 6.4 Photographed HS251TA CIE-I paper

The separately supplied one-page Principles of Management and Economics paper (HS251TA, CIE-I, 6 November 2025) contains five Part A questions worth two marks each and five Part B questions worth ten marks each. The printed rows were inspected visually before running a checksum-bound annotation through the current parser and the isolated API. The underlying OCR text layer has readable characters but loses the table's row and column order.

| Extraction path | Rows emitted | Printed identities matched out of 10 | Exact marks out of 10 |
|---|---:|---:|---:|
| Baseline API with CIE selected | 3 | 1 | 0 |
| Embedded positional text, tested directly | 7 | 4 | 0 |
| Fresh Tesseract OCR, automatic page segmentation | 5 | 2 | 1 |
| Fresh Tesseract OCR, single-block mode | 2 | 0 | 0 |

Each comparison uses the CIE assessment fallback, consistent with the upload form. The baseline API selected the plain-text extraction and imported an instruction as an unsectioned question plus two incorrect prompts using the same Part B question number. It emitted zero Part A quiz rows. The sole identity match was the duplicated number and did not yield an accurate complete question. The better fresh-OCR run also assigned one incorrect mark to a matched row. The ordinary low-text OCR trigger skipped this paper because it contained a substantial embedded text layer.

The baseline API retained the original PDF byte for byte, excluded pending rows from frequency, and rejected an exact copy with HTTP `409`. The isolated test covered extraction and archive behavior. Syllabus mapping and roadmap quality were outside this paper-only check.

### 6.5 Photographed table recovery

An isolated API replay of the same HS251TA CIE-I photo used local Tesseract with no network access. The importer traced the visible table rules, read each question cell individually, and associated each row with the printed marks column. With OCR enabled, the import returned HTTP `201` and recovered all 10 printed Part/number identities and all 10 marks. It classified all rows as CIE, split them into five quiz and five main questions, and kept the original PDF and page references. The printed Part A labels 2–4 supported reconstruction of labels 1 and 5. Both were flagged for source review.

Each recovered prompt contained a checked phrase from its printed row. The import recorded `table_ocr` in the audit log and returned HTTP `409` for an identical upload. All imported rows remained pending review and frequency returned zero. Prompt OCR still produced occasional character and punctuation errors, so a reviewer should compare the wording with the source before verifying a question. With OCR disabled, the import returned HTTP `422` with recovery guidance and created no source or question record.

The MA211TC packet retained its existing automatic extraction baseline of 63 out of 66 printed identities, 32 exact marks, and zero wrong marks. The photographed-table check covers one single-page RVCE layout. Additional photo layouts require independent evaluation.

### 6.6 Downloaded RVCE corpus replay

On 2026-12-06, the offline replay checked all 561 entries and 4,911 pages in the download inventory. Each PDF was checked against its recorded SHA-256 and page count. The run used revision `1e8b898` with the working-tree photographed-table recovery and the local Tesseract runtime. It evaluated the same extraction and scoping functions used by the backend. It omitted assessment form defaults so the counts show what the parser classified from the documents. The source documents and the detailed report remain local.

| Corpus category | PDFs tested | PDFs yielding candidates within the default upload limit | Over the 10 MiB upload cap | No candidates within the cap |
|---|---:|---:|---:|---:|
| CIE | 277 | 243 | 0 | 34 |
| SEE | 169 | 164 | 4 | 1 |
| Combined CIE and SEE packets | 84 | 80 | 4 | 0 |
| Syllabus | 31 | 31 | 0 | 0 |

The authenticated upload route returned HTTP `413` for all eight oversized papers and retained no paper records. Offline diagnostics continued for those PDFs to measure parser output. Across all papers, the parser emitted 8,913 candidate rows with 5,565 marks and a valid source page on every row. It detected 423 repeated page/part/number/subpart/assessment keys across 139 PDFs, and left the assessment undetermined on 4,033 rows. OCR recovered text on 596 of 641 low-text pages and produced the first candidates in 100 papers. The photographed-table gate rejected 23 CIE PDFs. Another 12 papers yielded no candidates outside that gate.

Visual spot checks confirmed 11 printed rows in the rejected `22MA11C` CIE-I table, including dotted IDs and a split main question. The rejected `22ES14E` CIE-II table contains 13 printed rows and repeats its table headers across the quiz and main sections. A photographed `EC234AI` Part B test contains nine prompts and subparts but yielded no rows. A Signals and Systems scheme-and-solution PDF also yielded zero rows, as expected from its printed header. These checks distinguish missing extraction from expected exclusions.

The syllabus parser found 895 distinct section slices across the 31 books, with 866 yielding concept candidates and 684 yielding unit-linked candidates. These are document-specific slices, including repeated courses across different books. It emitted 47,291 concept candidates, with 79 missing source pages across five files. The `AS266TEA` slice reproduced one cause. The selector omitted the physical page marker when a new course began on an already used PDF page, leaving the first 20 candidates in that slice without a page reference. The corpus counts measure output coverage and review workload. Printed-row, mark, concept, and topic-assignment accuracy require independently annotated sources.

A separate authenticated API replay paired the `AI253IA` syllabus and SEE paper in a disposable database. It generated 106 concept candidates across Units I–V and imported 17 pending question candidates. Frequency stayed at zero until one matching Unit I question and concept were verified for the smoke check. The Unit I frequency then showed one mapped main question, and the API persisted a three-session SEE roadmap. No bulk records were imported into the learner archive.

### 6.7 Corpus review and corrective replay

The corrective replay reran all 561 original PDFs against the same checksum-bound inventory. The parser verified the physical pages on all 47,478 syllabus concept candidates and reduced the count of candidates with a missing page from 79 to zero. Syllabus scoping retains the starting page marker when two courses begin on the same PDF page.

| Measure | Baseline | After changes |
|---|---:|---:|
| Papers with extraction candidates among 530 original PDFs | 495 | 511 |
| Original papers rejected by the photographed-table gate | 23 | 7 |
| Question candidates with a parsed mark | 5,565 | 5,650 |
| Repeated question identities in the diagnostic output | 423 | 351 |
| Papers with a repeated question identity | 139 | 125 |

The parser now recognizes detached dotted quiz labels and labels such as `2. (a)`. It skips identified exam instructions and scrutiny forms. The positioned table fallback recovered pending candidates from 16 previously rejected papers. It labels these extractions partial because OCR can miss rows or characters. The `22MA11C` CIE-I sample produced nine candidates from 11 printed rows. The API retained the printed suffix and rejected the paper under `22MA11B`. Rows sharing a printed location carry an archive warning so the reviewer can compare the candidates with the source. The conflict export lists 245 locations across 125 PDFs. Repeated locations can include printed alternatives.

All 19 original papers that still yielded zero candidates received a visual source check. Five were solution-only copies and remain excluded. The other 14 supplied 65 visibly legible questions or subparts for manual draft entry. An isolated API replay retained all 14 source PDFs and all 65 transcribed rows as pending. Frequency remained zero throughout. The draft includes source checksums and physical pages. It covers the selected questions only. Full question, mark, topic, and syllabus validation still requires row-by-row source review.

All eight original PDFs rejected by the 10 MiB upload cap have separate upload copies below that cap. The conversion preserved physical page count, size, order, and extracted digital text. Two image-only documents required rerendering their scanned pages. All eight derivatives yielded extraction candidates. OCR recovered fewer candidates from three derivatives than from their corresponding originals. Each derivative carries its source and derivative checksum, and the originals remain available for source review.

### 6.8 Source review and layout reconciliation

The 2026-12-07 replay processed all 561 checksum-matched originals and all 4,911 physical pages with zero file or parser errors. It evaluated 530 question-paper PDFs and 31 syllabus PDFs.

| Measure | Previous replay | Current replay |
|---|---:|---:|
| Paper PDFs yielding question candidates | 511 | 513 |
| Papers rejected by the photographed-table gate | 7 | 2 |
| Automatic question candidates | 8,888 | 9,097 |
| Candidates with a parsed mark | 5,650 | 5,757 |
| Repeated printed-location keys | 245 | 179 |
| Papers with a repeated key | 125 | 111 |
| Extra rows at repeated keys | 351 | 262 |
| Syllabus concept candidates retaining a physical page | 47,478 | 47,478 |

The checksum-keyed comparison found 177 repeated keys that persisted, two new repeated keys, and 68 prior keys that no longer repeated. Reconciled pages combine evidence from the text stream and layout. Punctuated instructions inside a shared-mark question stay with that question. The remaining export identifies each unresolved key by source checksum, physical page, Part, question number, subpart, and assessment. Rendered source checks confirmed that a network-analysis packet contained an administrative scrutiny sheet and that a discrete-mathematics paper printed genuine alternatives with distinct question numbers. Candidate and collision counts measure extraction coverage and review workload. The annotated MA211TC check retained 63 of 66 question identities and 32 exact marks with zero incorrect marks.

Every visible numbered question in the 14 earlier manual drafts was transcribed, expanding their 65 starting entries to 164. A further Explainable Artificial Intelligence scan supplied 16 rows for a combined 180 pending entries across 15 PDFs. The isolated API retained every original PDF byte for byte and reported zero frequency for every subject throughout the replay. The draft uses the visibly printed course code `22EM206` for the make-up SEE paper, records December 2024 for the `AI255TBA` CIE-II paper, and retains unknown years for three sources. The disposable API test used a placeholder year for those three sources because the current import form requires a year. Partial paper scope, shared marks, optional questions, and references to printed figures are recorded with the draft.

For `AI374TFB`, the original scan visibly prints the correct code while its invisible OCR layer reports `AL374TFB`. Default import rejected the mismatch. The manual scan confirmation accepted the checked code and saved all 16 rows as pending. Ten of the 17 PDFs that yielded no automatic candidates now have complete drafts for their supplied pages. The remaining seven are answer sheets, including the two newly excluded management and economics schemes. Some supplied pages are continuation sheets or individual parts of an exam. Coverage refers to the supplied pages.

All eight upload-size copies yielded candidates in the current replay. Three produced fewer candidates than the corresponding originals. The per-file report records both counts. OCR returned text for 596 of the 641 low-text pages, leaving 45 such pages across 32 papers for source review.

The per-file replay, conflict comparison, and transcriptions are private local evidence. The open review covers 179 current collisions, low-text pages and partial OCR, missing metadata, and independent checks of syllabus units, topic mapping, frequency, and roadmap quality. Archive verification used a disposable database.

### 6.9 Photographed pages and undated papers

The follow-up individually inspected all 45 pages that had previously returned empty OCR. Eight were blank or template pages, five contained answer material, and 32 contained question material. A bounded grayscale and contrast retry recovered text from 31 question pages and three answer pages. The parser emitted zero candidates from the five answer pages in the targeted replay. The remaining question page, physical page 22 of a `CS241AT` packet, shows 14 marked subparts worth 73 printed marks across the available choices. Those subparts were transcribed against the original page. Printed course and date metadata came from the preceding page of the SEE paper.

The isolated API replay saved 194 pending rows against 16 byte-identical source PDFs. Three source papers had no supported year. Their stored year is null. The earlier placeholder was eliminated from the replay. Pending rows continued to contribute zero verified frequency. A real-service regression with verified undated and dated rows showed that undated questions contribute to unfiltered totals while year bounds, dated buckets, and last-seen year rely on dated evidence. The roadmap recency score uses dated rows.

The option-parser pass uses visible left-column anchors when reconciling digital alternatives. When OCR loses a major number after a printed `OR`, the parser can retain supported prompt text as a partial, unnumbered row. Verification of that row requires a source-checked number. The review restriction persists when a learner clears or changes the topic mapping.

| Measure | Previous replay | Follow-up replay |
|---|---:|---:|
| Question-paper PDFs with candidates | 513 | 521 |
| Automatic question candidates | 9,097 | 9,284 |
| Candidates with a parsed mark | 5,757 | 5,816 |
| Repeated question-location keys | 179 | 174 |
| Papers with a repeated key | 111 | 110 |
| OCR pages yielding text | 596 | 630 |

All 561 originals and 4,911 physical pages were replayed with zero file errors. The 174 flagged keys include 168 that persisted and six newly surfaced keys. Four of those six retain the same physical location and changed assessment classification. The other two come from the same photographed `CS344AI` page in two PDFs. The per-location report preserves all unresolved rows for source review.

Three photographed question pages matched pixel for pixel in reduced-size previews across combined packets and standalone PDFs. Their serialized single-page PDF hashes differed. A scan fingerprint independently matched all three pairs using their underlying JPEG, crop and drawing information. The isolated `CS344AI` API replay verified one printed location, rejected verification of the same location on the matching scan in a different PDF, and counted one occurrence. The printed date on the shared page is Sept/Oct 2024, although the standalone filename says 2022.

The follow-up resolves handling of previously unreadable pages and undated records in the review workflow. Remaining source-location conflicts, mixed-packet metadata, and independent validation of syllabus units, topic associations, marks, and teaching quality remain open.

### 6.10 Repository sweep and source replay

The December 11 replay used the same 561 checksum-verified originals and 4,911 physical pages as §6.9. No input failed to open or parse. Two photographed tables still required manual intake. Candidate counts measure parser output before review.

| Measure | December 7 | December 11 replay |
|---|---:|---:|
| Question-paper PDFs with candidates | 521 / 530 | 521 / 530 |
| Question candidates | 9,284 | 9,181 |
| Candidates with a mark | 5,816 | 5,757 |
| Repeated printed locations | 174 | 168 |
| PDFs containing a repeated location | 110 | 109 |
| Syllabus course sections with identified units | 684 | 853 |
| Syllabus topic candidates without a physical source page | 0 | 0 |

The six cleared locations came from the earlier review queue. No new repeated location appeared. Combined packets contain both questions and answer schemes. Some rows were removed when recognizable scheme and scrutiny-page layouts were excluded. The change in total candidates is not a measurement of recall. Independent reviewers still need to resolve the open locations and evaluate missed questions, interpreted units, and topic associations.

On the annotated MA211TC packet, the selected extraction retained 63 of 66 printed identities. Exact marks rose from 32 to 34, with zero wrong marks, 29 blank marks on matched rows, and three missing rows. The 64-row 21CS45 control retained the same prompts and marks. A separate check across 16 syllabus selections from six PDFs preserved the physical page of every emitted topic. It recovered five units for MA231TB on page 10 and kept BT242TC and CD343AI on their respective pages.

### 6.11 MA211TC source comparison on 2026-12-16

The local evaluation paired the same checksum-bound paper and 2025 first-year syllabus using `scripts/evaluate_exam_layout.py`, the existing topic annotations and a new private mark-review export. The selected layout yielded 66 rows for 66 annotated identities. The earlier December 11 result was 63 matches and 34 exact marks.

| Measure | Observed result |
|---|---|
| Question identity | 66 matched, zero omitted, zero duplicate identities |
| Marks | 47 exact, zero incorrect, 19 blank |
| Mapping with `rvce-hybrid-lexical-v5` | 26 correct out of 38 expected assignments, zero incorrect assignments, 12 missed |
| Deliberate abstention | 1 of 1 correct |
| Retrieval | Expected topic in the first five for 30 of 38 assignments |

This is a development sample. It includes inferred labels that still require visual checks. Matching a location does not establish prompt fidelity. The score covers the parser and matcher together. It cannot isolate the benefit of either change or establish expected performance on unseen courses. Leave inferred rows pending, verify the 19 missing marks against the source and review the 12 missed assignments. Hold out entire independently annotated papers before calibrating or changing acceptance thresholds.

### 6.12 Corpus replay on 2026-12-16

The offline run checked the same 561 SHA-256 identities and 4,911 physical pages as the December 11 run. All files opened. OCR returned text for 630 pages in the 200 files selected for OCR. Only candidate output and provenance were compared. This evaluation cannot determine how many genuine questions were missed in unannotated papers.

| Measure | December 11 | December 16 |
|---|---:|---:|
| Question PDFs with extracted candidates | 521 of 530 | 521 of 530 |
| Candidate rows | 9,181 | 9,202 |
| Candidates with a mark | 5,757 | 5,795 |
| Repeated printed locations | 168 | 167 |
| PDFs with a repeated location | 109 | 108 |
| Syllabus sections with an identified unit | 853 | 853 of 984 |
| Invalid question pages or topics without a page | 0 | 0 |

An intermediate replay admitted solution steps as questions on page 19 of the CS344AI packet. The final parser excluded the reformatted key beginning on page 12 and resumed at the improvement paper on page 23. Comparing the final location sets against December 11 identifies one resolved location and no new locations. The private review queue records the checksum, physical page, Part, question, subpart, assessment and occurrence counts. Distinct prompts at a repeated location require inspection before acceptance.

The two photographed tables in AISE CIE-2 and POME improvement CIE still fail the reliability check. Use source-linked manual entry. Some zero-candidate files contain grading schemes. Review the nine empty files and 131 sections without a numbered unit individually before classifying them as extraction errors. No candidate was published or promoted to verified status by the replay.

## 7. Course-aware roadmap acceptance

APP-04 shall sample at least one approved representative course from each course type used by the scheduler: theory, numerical theory, theory/lab, programming, project, CAD/graphics, language, objective HSS, and health/practice. Reviewers shall annotate the printed profile fields, identify CIE/SEE-only scope, compare extracted and corrected workload, inspect hard unit/dependency order, and rate whether each generated activity belongs to the course and assessment mode. Semester cases shall include realistic explicit course selections, unavailable days, infeasible capacity, and reserved revision.

The acceptance report shall state profile-field precision, reviewer correction rate, absolute/percentage workload error, unit-order violations, inappropriate activity rate, capacity/deadline failures, and reviewer usefulness. Thresholds require an accountable academic/learning-quality decision before the benchmark is run. The deterministic factors and regression tests prevent software regressions but do not close APP-04 without that report.

## 8. RVCE CIE extraction review of 18 December 2026

The local replay covered the 749 unique source hashes in the 17 December inventory. It used 679 PDFs and 70 Word documents converted offline with LibreOffice. The 3,285 pages include conversion output. For a Word source, reviewers must confirm that all embedded photographs appear in that output. The replay read the source files without importing candidates into a live database. It bypassed the upload size check for 15 files above 10 MiB. The API retains its configured upload limits.

### 8.1 Extraction and evidence

1. Preserve physical page numbers across digital text and selective OCR. Parse explicit quiz and test headings, printed Parts A and B, numbered subparts, and OCR cells. Use the configured Part A convention when a printed label is absent.
2. Compare the existing text and layout result with the ruled table on the original PDF. A recognized row requires a printed number or anchored subpart, question text, marks and grading columns. Reject incomplete tables and stop on solution headings. Retain nested case tasks inside a single printed question cell.
3. On eligible photographs, try cell and positioned recovery. Where labels are unreadable, the last fallback requires both sections, aligned marks, and independent grading evidence for at least three quarters of the anchors. Leave unreadable values empty. Recovered rows remain partial.
4. Trim known administrative material and flag fragile notation, diagrams and OCR debris. Preserve the original paper. The authenticated GET /api/v1/exams/questions/{question_id}/preview endpoint applies existing paper access rules and returns a private PNG of the source cell or page. A page correction clears stale crop coordinates. Reviewers should open the full PDF for shared context and confirm the prompt, number, part, marks and course before verification.
5. Keep the archive review gate in place. A printed row, quiz variant or question bank entry alone cannot establish the frequency of an exam question. Do not promote candidates based on automated screening alone.

### 8.2 Measured results

The second full run was followed by a targeted replay of 105 PDFs and all 70 Word conversions for changes to answer filtering. The table uses the latest completed output per original hash.

| Measure | Previous | Rebuilt |
| --- | ---: | ---: |
| Files producing candidates | 690 | 661 |
| Files without candidates | 59 | 88 |
| Candidate rows | 8,020 | 7,449 |
| Quiz candidates | 1,685 | 1,977 |
| Main candidates | 6,335 | 5,472 |
| Rows with marks | 3,571 | 3,543 |
| Repeated source locations | 350 | 265 |
| Invalid page references | 0 | 0 |
| OCR processing problems | 3 | 0 |

All 7,449 candidates were screened. The local review queue contains 3,714 rows with at least one signal, including manual sample findings. Signals overlap. The parser marked 2,504 rows partial, including 626 requiring visual context. The run retained 1,064 cell coordinates. These counts measure coverage and review workload. They cannot estimate precision or recall.

The MA211TC CIE set yielded six quiz and eight main rows. Its four quiz variants yielded 24 rows. The previously rejected Cloud Computing, AISE and POME photographs yielded 10, 15 and 10 partial candidates respectively. Unreadable numbers and marks still require transcription. Of 33 files that lost all earlier candidates, 27 have scheme, answer or key indicators in their filenames. Review all 88 empty outputs against the sources to assess missed questions.

### 8.3 Limits and regression checks

Of the original 40 sampled candidates, six usable rows were retained, eight improved, nine administrative or answer rows were excluded and seventeen still require review. Improvement can mean a corrected section, boundary or mark. It does not guarantee exact transcription. Remaining risks include merged scan rows, missing case context, symbols and subscripts, undetected worked answers and incomplete Word conversions.

The measured output retains three Part B quiz entries from a marking scheme. A subsequent regression fix prevents a nested quiz heading from reopening a digital answer packet without a new paper masthead. Its focused test passed. The last container replays were declined, so no aggregate improvement is attributed to that fix.

For regression testing, run the exam boundary and PDF API tests. Run the mixed-page OCR regression in the OCR runtime. For a source-bound paper and its annotation, use scripts/evaluate_exam_layout.py to compare plain text, layout and selected extraction with the original PDF bytes. The local review package under tmp/cie-check/rebuilt contains the paper inventory, question text, review signals, empty outputs and sample comparisons. It contains private source material and stays outside version control.
