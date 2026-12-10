# Frontend Design Specification

**Document ID:** ILR-FE-001
**Version:** 3.4
**Status:** Implementation-complete development baseline
**Last reviewed:** 2026-12-11

## 1. Scope

The frontend is a React, Vite, and TypeScript single-page application for the RVCE syllabus workflow. Learners can create a private subject workspace under a controlled RVCE branch, scheme, and semester, optionally attach its syllabus in the same form, process the copy, inspect source-aware mapped topics, generate a study roadmap, and parse question papers to review topic frequency. The learner navigation contains Dashboard, My subjects, RVCE syllabus, Syllabus copies, Concept map, Study roadmap, Question frequency, and Account. Quizzes and progress tracking are not exposed in the learner UI; their backend endpoints and stored data remain for compatibility. Resource catalog management and AI-generated concept links are outside this release.

The shared API client converts FastAPI string and validation-array `detail` responses into readable UI messages. The production Nginx response policy supplies browser security headers. Its `connect-src` is rendered from the deployment-controlled `API_CONNECT_SRC` value so it can remain aligned with the build-time `VITE_API_URL`; operators must supply only approved API origins, never a path or browser-controlled input.

## 2. Structure

| Area | Location | Responsibility |
|---|---|---|
| Application shell | `frontend/src/App.tsx` | Routing, authenticated layout, and navigation |
| Pages | `frontend/src/pages/` | Route-level screens |
| Reusable UI | `frontend/src/components/` | Cards, lists, concept maps, roadmap items, and empty states |
| API clients | `frontend/src/services/` | Typed HTTP calls and token handling |
| Types | `frontend/src/types/` | Shared client-side contracts |
| Styling | `frontend/src/styles.css` | Global visual system and responsive layout |
| Async hook | `frontend/src/hooks/useAsync.ts` | Loading, error, and result state |

## 3. User journeys

1. A learner who opens a bookmarked workspace while signed out returns to the requested page after registration or sign-in. The bookmark retains its subject selection and any question fragment, including after a failed sign-in attempt.
2. The client stores the short-lived access token and sends it as a bearer token.
3. The dashboard shows the learner’s subject and mapped-topic counts. **Upcoming sessions** counts sessions with status `planned` in the newest saved active roadmap and previews the first three. The dashboard distinguishes a learner who has yet to create a plan from one whose plan has no remaining planned sessions.
4. In **My subjects**, the learner selects a manifest-backed RVCE branch, supported scheme, and semester, enters subject identity, and may attach a PDF immediately. The screen labels the result as personal unless it came from a verified catalog enrollment.
5. In **RVCE syllabus**, the learner sees the exact approved rows available in a selected scope before enrolling them. An empty approved scope links back to personal subject setup without implying verification.
6. The syllabus, concept-map, and question-frequency routes select the `course_id` in the URL when it appears in the learner’s subject list. Otherwise they select the first owned subject, if available. Course-card actions include the subject ID, and legacy `/resources` links preserve it when redirecting to syllabus copies. An unrecognized signed-in route opens the dashboard.
7. The learner generates source-aware concepts, reviews unit/page provenance in the map, and verifies the extracted course-planning profile. The profile panel exposes course type, L/T/P/EL hours, ordered units, CIE/SEE scope, source warnings, and review notes.
8. The learner generates a course plan or explicitly selects same-branch/scheme/semester subjects for a balanced semester plan. They choose full-term, CIE, SEE, or revision mode; date range; daily capacity; reserved revision time; and unavailable weekdays.
9. Typed roadmap cards show subject, activity, modality, unit, assessment scope, source page, evidence count, duration, status, and rationale. The learner can complete a session and optionally submit a mastery score. Selecting a historical evidence link opens the session’s subject archive and scrolls to the cited question, expanding the list when the row falls beyond the first 100.
10. The learner uploads past-paper PDFs for parsing and filters the archive and subject/topic frequency together by year, text, mapped topic, assessment, and format. Part A is stored as quiz items; Part B is counted as main questions for topic-frequency analytics. Pending matcher evidence makes ambiguity visible, and distinct exact multi-topic prompts remain reviewer decisions rather than silently inflating one topic.
11. Administrators can provision users with server-enforced roles and review RVCE syllabus candidates with their source provenance. A first-year `BE-UNMAPPED` candidate requires an RVCE program mapping before approval.

## 4. Client behavior requirements

- The client shall not embed secrets or trust user-provided authorization claims.
- API failures shall be surfaced as recoverable UI errors rather than silently ignored.
- Authenticated routes shall redirect unauthenticated users to the login page.
- A `401` from a protected request for the current session clears the local session and returns the learner to sign-in. The client discards responses belonging to an earlier session. Invalid credentials appear as an alert on the sign-in form so the learner can retry.
- Signing out in one tab closes the signed-in workspace in other open tabs for the same site. Successful account deletion clears both the token and cached learner profile.
- Browser-cached display metadata is optional and untrusted. The authenticated shell and dashboard share a decoder and display generic labels when the profile is malformed. The API enforces authorization.
- User-controlled text shall be rendered as text, not injected as HTML.
- API contract changes shall update the corresponding service and type definitions together.
- Loading and empty states shall be represented for screens that depend on remote data.
- Personal subject creation uses catalogued branch and scheme values. If the catalog is unavailable, the learner can still open their existing subjects. Once creation succeeds, the personal subject and its syllabus link remain available even if both the optional PDF upload and the subsequent list refresh fail. The upload and refresh errors are reported separately.
- Catalog enrollment is available only after approved rows load for the selected branch, scheme, and semester. Changing that selection clears the previous rows, enrollment result, and syllabus link. Enrollment stays disabled if the new scope is empty or fails to load.
- Changing subjects clears the previous subject’s syllabus sources, profile, concepts, archive evidence, and review drafts from the corresponding views. A late response for the previous subject cannot repopulate them. Both PDF pickers clear on a subject change or successful upload. A failed upload on the syllabus or paper screen keeps the file available for retry.
- In the question archive, the year range, text, topic, assessment, and format filters carry across a subject change. The syllabus-unit filter resets to **All units** because the unit choices belong to the selected subject.
- Dashboard totals and upcoming sessions come from the authenticated learner’s API data.
- Concept map entries shall show the syllabus unit and source page when available. Missing provenance is represented as unavailable and must not be fabricated.
- Roadmap generation shall use only syllabus-derived concepts and require a processed syllabus copy plus a generated concept map for the selected course.
- An available extracted planning profile requires learner verification before it can control a persisted roadmap. Source warnings remain visible during review. A unit with unknown hours displays a blank field and retains its unknown workload when left untouched. Entering `0` explicitly records zero hours.
- Semester generation shall require explicit course selections from one branch, scheme, and semester. The client shall not infer electives or option groups.
- On opening **Study roadmap**, generation waits for the owned subject list and the active-plan request. A saved plan restores its sessions, subject selection, mode, inclusive date range, daily capacity, revision minutes, and unavailable weekdays. A subject-list failure displays the error and disables generation. The form also reports scheduling and profile-review errors returned by the API.
- Session controls support complete, skip, restore, and reopen. Each session’s action buttons stay disabled until its own save finishes, even when the learner updates another session. Mastery is sent only with `completed`, and the UI explains that a concept closes once all its sessions are complete.
- SEE views shall not display a reviewed CIE-only unit returned by the backend. The client shall display backend assessment scope and never infer exclusions from labels.
- Question-paper import shall accept bounded PDF files and associate extracted prompts with the selected course subject; topic frequency shall expose year counts and repeated prompt counts.
- The question archive offers an expandable correction form on every question and keeps a link to its retained PDF. Editing the prompt clears the topic selection. A failed save preserves the current draft. A successful save refreshes the active filters and retains unfinished edits on other visible rows.
- The missing-question form lists the active subject's retained PDFs independently of archive filters and opens the selected paper at the entered page. Successful transcription refreshes the archive with the ordinary pending-review state. The entered draft stays available after a duplicate-location or invalid-page error.
- AI-generated website links are not part of this release. Their provider, credentials, grounding, link validation, and review behavior require a later approved design.

## 5. Build and delivery

The production build is generated with `npm run build` and served from the frontend container. The Docker image uses a multi-stage Node build and a static web server runtime. CI performs dependency installation from `package-lock.json` and runs the production build.

Route-level lazy loading is implemented to reduce the initial bundle. The concept map and question-frequency page chunks should be monitored in production.

## 6. Accessibility and usability backlog

On mobile, the collapsed sidebar is outside the keyboard tab order. Opening navigation moves focus to its close button. Escape within the sidebar, the close button, a navigation link, or the profile link closes the menu and returns focus to the navigation toggle.

The baseline adds labeled navigation, icon-button names, semantic status/error announcements, account form labels, keyboard smoke coverage, and a CI Lighthouse accessibility audit. The release owner must review focus order, color contrast, responsive behavior, and screen-reader behavior on the deployed theme.
