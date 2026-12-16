# Course and semester roadmap feasibility

**Document ID:** ILR-ROAD-001
**Version:** 1.0
**Last reviewed:** 2026-12-16
**Status:** Local engineering verification. Academic acceptance remains open under [APP-04](remaining-targets.md).

## 1. Scope

This supplement covers the [roadmap API](api-specification.md#42-roadmap-generation-contract)
and [course-aware scheduling model](ml-and-scoring.md#6-course-aware-roadmap-model).
Request and response fields, the v2 priority weights, v3 session identifier, course templates,
assessment filters and question evidence rules are unchanged. The corrections apply to newly
generated plans. Existing stored plans retain their original sequence and minutes.

## 2. Ordering and effort

1. The API supplies eligible concepts, accepted dependencies and parent links. The graph
   checks cycles iteratively. An unnumbered prerequisite inherits the earliest printed unit
   that depends on it, including through intermediate prerequisites. This is a scheduling
   constraint only. Source labels stay intact. Unrelated unnumbered work follows printed
   units. A later printed prerequisite for an earlier unit blocks generation.
2. Within each unit, a dependent follows every prerequisite layer. The existing priority
   score breaks ties within a layer. A descendant reached along multiple paths counts once.
3. After mode and mastery adjustment, each concept contributes at least ten minutes.
   If the whole activity mix cannot fit in ten-minute blocks, retain the opening step
   and remove the lowest-weight remaining steps first, dropping later ties first.
   For example, a short project starts with planning before prototyping.
4. Apply the template proportions to the full adjusted total. Fix shares below ten minutes
   at ten and redistribute the balance proportionally. Award leftover whole minutes by
   largest fractional remainder, breaking ties in template order. For 60 theory minutes,
   learning, application, retrieval and review receive 25, 14, 11 and 10 minutes.
   For 200 project minutes, prototyping receives the full 45% share of 90 minutes.

## 3. Calendar feasibility

Capacity equals daily minutes multiplied by the count of eligible dates, inclusive of both
endpoints and excluding unavailable weekdays. Required minutes include every teaching activity
and reserved final revision. An empty calendar, nonpositive duration or session limit, or
teaching after final revision in one queue is invalid. Persistence rejects a shortfall with
HTTP 422. For 121 minutes over two 60-minute days, the error reports one minute short and
a minimum of 61 minutes per study day. Extending the window is another remedy. Previews may
stop at capacity and retain the API's partial-work disclosure.

The calendar gives the least-served active course the next turn, rotating ties. It divides
daily minutes across active courses and redistributes unused shares as queues finish.
For example, a 60-minute activity and six ten-minute activities in another course each get
30 minutes per day over two 60-minute days. When equal shares fall below ten minutes, the
scheduler rotates ten-minute turns as capacity permits. A calendar segment may be shorter
at a day, share or activity boundary. The API caps sessions at 60 minutes.

All teaching precedes reserved revision across the semester. Segments retain activity order,
source references and evidence IDs. The separate legacy daily-budget helper also splits
oversized items and starts on day zero.

## 4. Verification and acceptance

On 2026-12-15, 66 targeted tests passed locally under CPython 3.12.10 with disposable SQLite
and Redis disabled. The run included 25 [feasibility cases](../ml/tests/test_plan_feasibility.py),
the course template and learning engine suites, and both backend roadmap suites.

```powershell
$env:INTEGRATION_TESTS = '0'
$env:REDIS_URL = 'disabled://offline'
$base = Join-Path ([System.IO.Path]::GetTempPath()) ('rvce-p5-' + [guid]::NewGuid().ToString('N'))
& .venv-verification/tools/python.exe -B -m pytest -p no:cacheprovider --basetemp=$base -q `
  ml/tests/test_plan_feasibility.py ml/tests/test_course_roadmap.py ml/tests/test_learning_engine_v2.py `
  backend/tests/test_course_aware_roadmaps.py backend/tests/test_roadmap_scheduling.py
```

These checks establish minute conservation and ordering on synthetic fixtures. The scheduler
uses supplied concept estimates and models practical work as divisible study time. It does
not check lab access, equipment availability or pedagogical suitability. Under the
[academic review protocol](academic-review-protocol.md), reviewers still need to compare
authorized profiles and generated schedules across all nine course types, record workload
error and feasibility separately from usefulness, and approve thresholds and decisions.
