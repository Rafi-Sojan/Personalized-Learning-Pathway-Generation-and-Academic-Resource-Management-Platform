# Evaluation and Acceptance Plan

**Document ID:** ILR-EVAL-001
**Version:** 2.10
**Status:** Implementation-complete development baseline
**Last reviewed:** 2026-12-06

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

## 7. Course-aware roadmap acceptance

APP-04 shall sample at least one approved representative course from each course type used by the scheduler: theory, numerical theory, theory/lab, programming, project, CAD/graphics, language, objective HSS, and health/practice. Reviewers shall annotate the printed profile fields, identify CIE/SEE-only scope, compare extracted and corrected workload, inspect hard unit/dependency order, and rate whether each generated activity belongs to the course and assessment mode. Semester cases shall include realistic explicit course selections, unavailable days, infeasible capacity, and reserved revision.

The acceptance report shall state profile-field precision, reviewer correction rate, absolute/percentage workload error, unit-order violations, inappropriate activity rate, capacity/deadline failures, and reviewer usefulness. Thresholds require an accountable academic/learning-quality decision before the benchmark is run. The deterministic factors and regression tests prevent software regressions but do not close APP-04 without that report.
