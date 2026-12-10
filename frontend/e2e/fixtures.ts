import type { Page } from '@playwright/test'

export const courseFixture = { id: 'course-1', title: 'Python', code: 'CS101', description: '', progress: 0, concept_count: 1, program_code: 'CS', scheme_year: 2022, semester: 3, origin: 'personal', catalog_course_id: null, syllabus_source_count: 0, syllabus_status: 'not_uploaded' }
export const secondCourseFixture = { ...courseFixture, id: 'course-2', title: 'Data Structures', code: 'CS201' }
export const emptyFrequency = { course_id: 'course-2', question_count: 0, main_question_count: 0, mapped_main_question_count: 0, unmapped_main_question_count: 0, quiz_count: 0, year_from: null, year_to: null, topics: [] }
export const firstFrequency = { course_id: 'course-1', question_count: 1, main_question_count: 1, mapped_main_question_count: 1, unmapped_main_question_count: 0, quiz_count: 0, year_from: null, year_to: null, topics: [{ topic_key: 'python-variables', topic_name: 'Python variables', question_count: 1, repeat_count: 0, last_seen: 2025, total_marks: 10, supporting_questions: [{ id: 'question-1', year: 2025, source: 'CIE 1', source_document: 'cie-1.pdf', source_page: 1, marks: 10 }], year_counts: [{ year: 2025, count: 1 }] }] }
export const firstQuestion = { id: 'question-1', course_id: 'course-1', source: 'CIE 1', source_document: 'cie-1.pdf', source_resource_id: null, exam_year: 2025, prompt: 'Explain the first subject topic.', concept_id: 'concept-1', topic_label: 'Python variables', difficulty: null, paper_part: 'B', question_kind: 'main', question_number: '1', subpart: null, marks: 10, source_page: 1, assessment_type: 'test', question_format: 'long', mapping_confidence: 0.9, mapping_metadata: { status: 'matched', model_version: 'rvce-hybrid-lexical-v3', margin: 0.2, explanation: 'Selected Python variables.', candidates: [] }, review_status: 'verified' }
export const firstConcept = { id: 'concept-1', name: 'Python variables', course_id: 'course-1', difficulty: 1, status: 'not_started', prerequisites: [], suggested_prerequisites: [], unit_label: 'I', unit_sequence: 1, source_page: 1, syllabus_version_id: 'version-1', parent_concept_id: null, estimated_minutes: 30, review_status: 'verified' }
export const secondConcept = { ...firstConcept, id: 'concept-2', name: 'Linked lists', course_id: 'course-2', unit_label: 'II' }

/** Prepare an authenticated learner and deterministic syllabus API responses. */
export async function prepareSyllabusWorkspace(page: Page) {
  await page.addInitScript(() => {
    if (location.pathname === '/login') return
    localStorage.setItem('access_token', 'test-token')
    localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' }))
  })
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture] }))
  await page.route('**/api/v1/syllabus/sources?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/syllabus/profile?*', (route) => route.fulfill({ json: { available: false } }))
  await page.route('**/api/v1/syllabus/records?*', (route) => route.fulfill({ json: [] }))
}
