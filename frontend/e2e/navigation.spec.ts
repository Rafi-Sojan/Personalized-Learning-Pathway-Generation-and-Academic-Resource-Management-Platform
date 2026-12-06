import { expect, test, type Page } from '@playwright/test'

const courseFixture = { id: 'course-1', title: 'Python', code: 'CS101', description: '', progress: 0, concept_count: 1, program_code: 'CS', scheme_year: 2022, semester: 3, origin: 'personal', catalog_course_id: null, syllabus_source_count: 0, syllabus_status: 'not_uploaded' }
const secondCourseFixture = { ...courseFixture, id: 'course-2', title: 'Data Structures', code: 'CS201' }
const emptyFrequency = { course_id: 'course-2', question_count: 0, main_question_count: 0, mapped_main_question_count: 0, unmapped_main_question_count: 0, quiz_count: 0, year_from: null, year_to: null, topics: [] }
const firstFrequency = { course_id: 'course-1', question_count: 1, main_question_count: 1, mapped_main_question_count: 1, unmapped_main_question_count: 0, quiz_count: 0, year_from: null, year_to: null, topics: [{ topic_key: 'python-variables', topic_name: 'Python variables', question_count: 1, repeat_count: 0, last_seen: 2025, total_marks: 10, supporting_questions: [{ id: 'question-1', year: 2025, source: 'CIE 1', source_document: 'cie-1.pdf', source_page: 1, marks: 10 }], year_counts: [{ year: 2025, count: 1 }] }] }
const firstQuestion = { id: 'question-1', course_id: 'course-1', source: 'CIE 1', source_document: 'cie-1.pdf', source_resource_id: null, exam_year: 2025, prompt: 'Explain the first subject topic.', concept_id: 'concept-1', topic_label: 'Python variables', difficulty: null, paper_part: 'B', question_kind: 'main', question_number: '1', subpart: null, marks: 10, source_page: 1, assessment_type: 'test', question_format: 'long', mapping_confidence: 0.9, mapping_metadata: { status: 'matched', model_version: 'rvce-hybrid-lexical-v3', margin: 0.2, explanation: 'Selected Python variables.', candidates: [] }, review_status: 'verified' }
const firstConcept = { id: 'concept-1', name: 'Python variables', course_id: 'course-1', difficulty: 1, status: 'not_started', prerequisites: [], suggested_prerequisites: [], unit_label: 'I', unit_sequence: 1, source_page: 1, syllabus_version_id: 'version-1', parent_concept_id: null, estimated_minutes: 30, review_status: 'verified' }
const secondConcept = { ...firstConcept, id: 'concept-2', name: 'Linked lists', course_id: 'course-2', unit_label: 'II' }

/** Prepare an authenticated learner and deterministic syllabus API responses. */
async function prepareSyllabusWorkspace(page: Page) {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture] }))
  await page.route('**/api/v1/syllabus/sources?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/syllabus/records?*', (route) => route.fulfill({ json: [] }))
}

test('unauthenticated visitors are directed to login', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: /welcome back/i })).toBeVisible()
})

test('login screen exposes labeled controls', async ({ page }) => {
  await page.goto('/login')
  await expect(page.getByLabel(/email/i)).toBeVisible()
  await expect(page.getByLabel(/password/i)).toBeVisible()
  await expect(page.getByRole('button', { name: /sign in|log in/i })).toBeVisible()
})

test('successful login enters the authenticated workspace', async ({ page }) => {
  await page.route('**/api/v1/auth/login', (route) => route.fulfill({ json: { access_token: 'test-token', token_type: 'bearer', user: { id: 'student', email: 'student@example.com', name: 'Student', role: 'student' } } }))
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/concepts**', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/roadmap/history', (route) => route.fulfill({ json: [] }))
  await page.goto('/login')
  await page.getByLabel(/email/i).fill('student@example.com')
  await page.getByLabel(/password/i).fill('test-password')
  await page.getByRole('button', { name: /sign in/i }).click()
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByRole('heading', { name: /good|welcome|dashboard/i })).toBeVisible()
})

test('malformed cached user metadata does not crash the authenticated workspace', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', '{not-json') })
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/concepts**', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/roadmap/history', (route) => route.fulfill({ json: [] }))

  await page.goto('/')

  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByRole('heading', { name: /^Good (morning|afternoon|evening), learner\.$/ })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Primary navigation' }).getByRole('link', { name: 'Account' })).toBeVisible()
})

test('authenticated learner can open the syllabus intake workflow', async ({ page }) => {
  await prepareSyllabusWorkspace(page)
  await page.goto('/syllabus')
  await expect(page.getByRole('heading', { name: 'Syllabus copies' })).toBeVisible()
  await expect(page.getByLabel('PDF copy')).toBeVisible()
})



test('legacy resource route redirects to syllabus copies', async ({ page }) => {
  await prepareSyllabusWorkspace(page)
  await page.goto('/resources')

  await expect(page).toHaveURL(/\/syllabus(?:\?.*)?$/)

  // Wait for asynchronous course selection.
  await expect.poll(() => {
    const url = new URL(page.url())
    return url.searchParams.get('course_id')
  }).toBe('course-1')

  expect(new URL(page.url()).pathname).toBe('/syllabus')

  await expect(
    page.getByRole('heading', { name: 'Syllabus copies' })
  ).toBeVisible()
})


test('learner can create a branch-scoped personal subject', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  let courses = [] as typeof courseFixture[]
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: { program_schemes: [{ code: 'AI', name: 'Artificial Intelligence and Machine Learning', schemes: [2022], aliases: ['AIML'] }], common_first_year_schemes: [2025] } }))
  await page.route('**/api/v1/courses', async (route) => {
    if (route.request().method() === 'POST') {
      const payload = route.request().postDataJSON() as { code: string; title: string; program_code: string; scheme_year: number; semester: number }
      expect(payload).toMatchObject({ code: 'AI253IA', title: 'Deep Learning', program_code: 'AI', scheme_year: 2022, semester: 5 })
      courses = [{ ...courseFixture, id: 'course-ai', code: payload.code, title: payload.title, program_code: payload.program_code, scheme_year: payload.scheme_year, semester: payload.semester }]
      await route.fulfill({ status: 201, json: courses[0] })
      return
    }
    await route.fulfill({ json: courses })
  })

  await page.goto('/courses')
  await page.getByLabel('Semester').selectOption('5')
  await page.getByLabel('Subject code').fill('AI253IA')
  await page.getByLabel('Subject title').fill('Deep Learning')
  await page.getByRole('button', { name: 'Add subject', exact: true }).click()

  await expect(page.getByRole('status')).toContainText('Subject added')
  await expect(page.getByRole('heading', { name: 'Deep Learning' })).toBeVisible()
  await expect(page.getByText('AI · 2022 scheme · Semester 5')).toBeVisible()
})

test('successful subject and syllabus onboarding links to source processing', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  let courses = [] as typeof courseFixture[]
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: { program_schemes: [{ code: 'AI', name: 'Artificial Intelligence and Machine Learning', schemes: [2022], aliases: ['AIML'] }], common_first_year_schemes: [2025] } }))
  await page.route('**/api/v1/courses', async (route) => {
    if (route.request().method() === 'POST') {
      courses = [{ ...courseFixture, id: 'course-ai', code: 'AI253IA', title: 'Deep Learning', program_code: 'AI', scheme_year: 2022, semester: 5, syllabus_source_count: 1, syllabus_status: 'uploaded' }]
      await route.fulfill({ status: 201, json: courses[0] })
      return
    }
    await route.fulfill({ json: courses })
  })
  await page.route('**/api/v1/syllabus/sources/upload?*', (route) => route.fulfill({ status: 201, json: { id: 'source-ai', title: 'deep-learning.pdf', kind: 'syllabus_pdf', url: '', duration_minutes: 0, processing_status: 'uploaded' } }))

  await page.goto('/courses')
  await page.getByLabel('Semester').selectOption('5')
  await page.getByLabel('Subject code').fill('AI253IA')
  await page.getByLabel('Subject title').fill('Deep Learning')
  await page.getByLabel('Syllabus PDF optional now').setInputFiles({ name: 'deep-learning.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4') })
  await page.getByRole('button', { name: 'Add subject and syllabus' }).click()

  await expect(page.getByRole('status')).toContainText('Subject and syllabus copy added')
  await expect(page.getByRole('link', { name: 'Open syllabus workflow' })).toHaveAttribute('href', '/syllabus?course_id=course-ai')
})

test('a failed optional syllabus upload does not leave a duplicate subject form populated', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  let courses = [] as typeof courseFixture[]
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: { program_schemes: [{ code: 'AI', name: 'Artificial Intelligence and Machine Learning', schemes: [2022], aliases: ['AIML'] }], common_first_year_schemes: [2025] } }))
  await page.route('**/api/v1/courses', async (route) => {
    if (route.request().method() === 'POST') {
      courses = [{ ...courseFixture, id: 'course-ai', code: 'AI253IA', title: 'Deep Learning', program_code: 'AI', scheme_year: 2022, semester: 5 }]
      await route.fulfill({ status: 201, json: courses[0] })
      return
    }
    await route.fulfill({ json: courses })
  })
  await page.route('**/api/v1/syllabus/sources/upload?*', (route) => route.fulfill({ status: 503, json: { detail: 'Temporary storage failure' } }))

  await page.goto('/courses')
  await page.getByLabel('Semester').selectOption('5')
  await page.getByLabel('Subject code').fill('AI253IA')
  await page.getByLabel('Subject title').fill('Deep Learning')
  await page.getByLabel('Syllabus PDF optional now').setInputFiles({ name: 'syllabus.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4') })
  await page.getByRole('button', { name: 'Add subject and syllabus' }).click()

  await expect(page.getByRole('alert')).toContainText('Subject created, but the syllabus copy was not attached')
  await expect(page.getByLabel('Subject code')).toHaveValue('')
  await expect(page.getByLabel('Subject title')).toHaveValue('')
  await expect(page.getByRole('link', { name: 'Open the created subject' })).toHaveAttribute('href', '/syllabus?course_id=course-ai')
})

test('catalog enrollment never reuses rows from a failed replacement scope request', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: { program_schemes: [{ code: 'AI', name: 'Artificial Intelligence and Machine Learning', schemes: [2022], aliases: ['AIML'] }], common_first_year_schemes: [2022] } }))
  await page.route('**/api/v1/catalog/rvce/courses?*', (route) => {
    const url = new URL(route.request().url())
    if (url.searchParams.get('semester') === '1') {
      return route.fulfill({ json: [{ id: 'catalog-1', program_code: 'AI', scheme_year: 2022, semester: 1, course_code: 'MA211TC', title: 'Linear Algebra', credits: 4, source_filename: 'official.pdf', source_page: 11, source_checksum: 'checksum', verification_status: 'academic_verified' }] })
    }
    return route.fulfill({ status: 503, json: { detail: 'Catalog service unavailable' } })
  })

  await page.goto('/rvce')
  await expect(page.getByText('MA211TC · Linear Algebra')).toBeVisible()
  await page.getByLabel('Semester').selectOption('5')

  await expect(page.getByRole('alert')).toContainText('Catalog service unavailable')
  await expect(page.getByText('MA211TC · Linear Algebra')).not.toBeVisible()
  await expect(page.getByRole('button', { name: /add .*verified subject/i })).toBeDisabled()
})

test('changing concept-map subjects clears old concepts while the replacement is loading', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture, secondCourseFixture] }))
  await page.route('**/api/v1/concepts?*', async (route) => {
    const courseId = new URL(route.request().url()).searchParams.get('course_id')
    if (courseId === 'course-2') await new Promise((resolve) => setTimeout(resolve, 350))
    await route.fulfill({ json: courseId === 'course-2' ? [secondConcept] : [firstConcept] })
  })

  await page.goto('/concepts?course_id=course-1')
  await expect(page.getByText(/Python variables/)).toBeVisible()
  await page.getByLabel('Subject').selectOption('course-2')

  await expect(page.getByText('Loading concepts…')).toBeVisible()
  await expect(page.getByText(/Python variables/)).not.toBeVisible()
  await expect(page.getByText(/Linked lists/)).toBeVisible()
})

test('changing question-frequency subjects clears old archive evidence while the replacement is loading', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture, secondCourseFixture] }))
  await page.route('**/api/v1/exams/questions?*', async (route) => {
    const courseId = new URL(route.request().url()).searchParams.get('course_id')
    if (courseId === 'course-2') await new Promise((resolve) => setTimeout(resolve, 350))
    await route.fulfill({ json: courseId === 'course-1' ? [firstQuestion] : [] })
  })
  await page.route('**/api/v1/exams/frequency?*', async (route) => {
    const courseId = new URL(route.request().url()).searchParams.get('course_id')
    if (courseId === 'course-2') await new Promise((resolve) => setTimeout(resolve, 350))
    await route.fulfill({ json: courseId === 'course-1' ? firstFrequency : emptyFrequency })
  })
  await page.route('**/api/v1/concepts?*', (route) => {
    const courseId = new URL(route.request().url()).searchParams.get('course_id')
    return route.fulfill({ json: courseId === 'course-1' ? [firstConcept] : [secondConcept] })
  })

  await page.goto('/exams?course_id=course-1')
  await expect(page.getByText('1. Explain the first subject topic.', { exact: true })).toBeVisible()
  await page.getByLabel('Subject').first().selectOption('course-2')

  await expect(page.getByText('Updating subject statistics…')).toBeVisible()
  await expect(page.getByText('1. Explain the first subject topic.', { exact: true })).not.toBeVisible()
  await expect(page.getByText('No questions in the selected archive view.')).toBeVisible()
})

test('question-frequency filters are sent to both the archive and frequency endpoints', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  const questionRequests: URL[] = []
  const frequencyRequests: URL[] = []
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture] }))
  await page.route('**/api/v1/exams/questions?*', (route) => {
    questionRequests.push(new URL(route.request().url()))
    return route.fulfill({ json: [firstQuestion] })
  })
  await page.route('**/api/v1/exams/frequency?*', (route) => {
    frequencyRequests.push(new URL(route.request().url()))
    return route.fulfill({ json: firstFrequency })
  })
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [firstConcept] }))

  await page.goto('/exams?course_id=course-1')
  await expect(page.getByText('1. Explain the first subject topic.', { exact: true })).toBeVisible()
  const filters = page.getByRole('group', { name: 'Question filters' })
  await filters.getByLabel('Find in question text').fill('first subject')
  await filters.getByLabel('Topic', { exact: true }).fill('Python variables')
  await filters.getByLabel('Assessment type').selectOption('test')
  await filters.getByLabel('Question format').selectOption('long')
  await filters.getByLabel('Syllabus unit').selectOption('I')

  const hasSharedFilters = (requests: URL[]) => requests.some((url) => (
    url.searchParams.get('search') === 'first subject'
    && url.searchParams.get('topic') === 'Python variables'
    && url.searchParams.get('assessment_type') === 'test'
    && url.searchParams.get('question_format') === 'long'
    && url.searchParams.get('unit_label') === 'I'
  ))
  await expect.poll(() => hasSharedFilters(questionRequests) && hasSharedFilters(frequencyRequests)).toBe(true)
  await expect(page.getByText('These filters apply to both the searchable archive and the verified frequency evidence.')).toBeVisible()
})

test('repeat evidence opens its private PDF independently of the archive rows', async ({ page }) => {
  await prepareSyllabusWorkspace(page)
  // Test the URL sent to the popup without relying on the headless browser's PDF viewer.
  await page.addInitScript(() => {
    window.open = () => ({
      location: { set href(value: string) { document.body.dataset.paperTarget = value } },
      close() {},
    } as unknown as Window)
  })
  const evidence = { id: 'older-row', year: 2024, source: 'CIE 1', source_document: 'older.pdf', source_resource_id: 'older-paper', source_page: 2, marks: 5 }
  await page.route('**/api/v1/exams/questions?*', (route) => route.fulfill({ json: [firstQuestion] }))
  await page.route('**/api/v1/exams/papers?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [firstConcept] }))
  await page.route('**/api/v1/exams/frequency?*', (route) => route.fulfill({
    json: { ...firstFrequency, repeated_questions: [{
      prompt: 'Explain binary search trees.', question_count: 2,
      year_counts: [{ year: 2024, count: 1 }, { year: 2025, count: 1 }],
      supporting_questions: [evidence, { ...evidence, id: 'newer-row', year: 2025, source_resource_id: null }],
    }] },
  }))
  await page.route('**/api/v1/exams/papers/older-paper', (route) => route.fulfill({
    contentType: 'application/pdf', body: '%PDF-1.4\n%%EOF',
  }))
  await page.goto('/exams?course_id=course-1')
  await expect(page.getByRole('heading', { name: 'Repeated question wording' })).toBeVisible()
  const repeat = page.locator('article').filter({ hasText: 'Explain binary search trees.' })
  await repeat.getByText('2 source occurrences').click()
  const request = page.waitForRequest('**/api/v1/exams/papers/older-paper')
  await repeat.getByRole('button', { name: 'Open source paper 2024 · older.pdf · p. 2' }).click()
  expect((await request).headers()['authorization']).toBe('Bearer test-token')
  await expect(page.locator('body')).toHaveAttribute('data-paper-target', /blob:.*#page=2$/)
})

test('photographed-paper validation keeps the selected file for first-question transcription', async ({ page }) => {
  await prepareSyllabusWorkspace(page)
  await page.route('**/api/v1/exams/questions?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/exams/papers?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/exams/frequency?*', (route) => route.fulfill({ json: emptyFrequency }))
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/exams/import-pdf?*', (route) => {
    const body = route.request().postDataBuffer()?.toString() ?? ''
    if (body.includes('name="first_question"')) {
      expect(body).toContain('"prompt":"Explain FPGA design flow with a diagram."')
      expect(body).not.toContain('name="exam_year"')
      expect(body).toContain('"question_number":"1"')
      expect(body).toContain('"subpart":"a"')
      expect(body).toMatch(/name="printed_course_code"\r\n\r\nCS101\r\n/)
      return route.fulfill({ status: 201, json: [{ ...firstQuestion, review_status: 'pending_review' }] })
    }
    return route.fulfill({ status: 422, json: { detail: 'The photographed table has unreliable Part A/B question labels. Enable OCR or upload a clearer PDF.' } })
  })

  await page.goto('/exams?course_id=course-1')
  const form = page.locator('form').filter({ has: page.getByRole('button', { name: 'Import paper' }) })
  const file = form.getByLabel('PDF file')
  await form.getByLabel('Paper / exam name').fill('Photographed CIE paper')
  await file.setInputFiles({ name: 'photo.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.7\n%%EOF') })
  await form.getByRole('button', { name: 'Import paper' }).click()
  await expect(form.getByRole('alert')).toContainText('Enable OCR or upload a clearer PDF.')
  await expect(file).toHaveValue(/photo\.pdf$/)
  await expect(form.getByRole('button', { name: 'Import paper' })).toBeEnabled()
  await form.getByRole('checkbox', { name: 'Enter the first question manually' }).check()
  await form.getByLabel('Question text').fill('Explain FPGA design flow with a diagram.')
  await form.getByLabel('Paper part').selectOption('B')
  await form.getByLabel('Printed question number').fill('1')
  await form.getByLabel('Printed subpart').fill('a')
  await form.getByLabel('Printed course code').fill('CS101')
  await form.getByRole('button', { name: 'Import paper' }).click()
  await expect(page.getByRole('status')).toHaveText('Saved the first question from photo.pdf for review.')
})

test('question corrections retain the draft after a source-page error and clear a stale mapping', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('access_token', 'test-token')
    localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' }))
  })
  let record = { ...firstQuestion, mapping_metadata: { ...firstQuestion.mapping_metadata, source_label_inferred: true }, review_status: 'pending_review', source_resource_id: 'paper-1' }
  const otherRecord = { ...record, id: 'question-2', question_number: '2', prompt: 'Describe the second question.' }
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture] }))
  await page.route('**/api/v1/exams/questions?*', (route) => route.fulfill({ json: [record, otherRecord] }))
  await page.route('**/api/v1/exams/frequency?*', (route) => route.fulfill({ json: { ...emptyFrequency, course_id: 'course-1' } }))
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [firstConcept] }))
  await page.route('**/api/v1/exams/questions/question-1/review?*', async (route) => {
    const request = route.request()
    const corrections = request.postDataJSON()
    expect(new URL(request.url()).searchParams.get('clear_concept')).toBe('true')
    if (corrections.source_page === 99) {
      await route.fulfill({ status: 422, json: { detail: 'The source page exceeds the retained PDF page count' } })
      return
    }
    expect(corrections).toEqual({
      prompt: 'Explain the corrected question text.', source_page: 2, marks: null, question_number: '3',
    })
    record = { ...record, ...corrections, review_status: 'verified', concept_id: null, topic_label: 'Unmapped' }
    await route.fulfill({ json: record })
  })

  await page.goto('/exams?course_id=course-1')
  const question = page.locator('#question-question-1')
  await expect(question.getByText('Confirm this reconstructed question number on the original paper before verification.')).toBeVisible()
  const other = page.locator('#question-question-2')
  await other.getByText('Review extracted question', { exact: true }).click()
  await other.getByLabel('Question text').fill('Retain this unfinished review.')
  await question.getByText('Review extracted question', { exact: true }).click()
  await expect(question.getByLabel('Syllabus concept')).toHaveValue('concept-1')
  await question.getByLabel('Question text').fill('Explain the corrected question text.')
  await expect(question.getByLabel('Syllabus concept')).toHaveValue('')
  await question.getByLabel('Printed question number').fill('3')
  await question.getByLabel('Marks', { exact: true }).fill('')
  await question.getByLabel('PDF page').fill('99')
  await question.getByRole('button', { name: 'Verify record' }).click()
  await expect(question.getByRole('alert')).toContainText('exceeds the retained PDF')
  await expect(question.getByLabel('Question text')).toHaveValue('Explain the corrected question text.')
  await question.getByLabel('PDF page').fill('2')
  await question.getByRole('button', { name: 'Verify record' }).click()
  await expect(page.getByRole('status')).toHaveText('Question review saved.')
  await expect(question.getByText('3. Explain the corrected question text.', { exact: true })).toBeVisible()
  await expect(question.getByRole('button', { name: 'Open original PDF · page 2' })).toBeVisible()
  await expect(question.getByText('Review again', { exact: true })).toBeVisible()
  await expect(other.getByLabel('Question text')).toHaveValue('Retain this unfinished review.')
})

test('a learner can transcribe a missed question from a retained paper', async ({ page }) => {
  await prepareSyllabusWorkspace(page)
  let archive = [firstQuestion]
  await page.route('**/api/v1/exams/questions?*', (route) => route.fulfill({ json: archive }))
  await page.route('**/api/v1/exams/frequency?*', (route) => route.fulfill({ json: firstFrequency }))
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [firstConcept] }))
  await page.route('**/api/v1/exams/papers?*', (route) => {
    expect(new URL(route.request().url()).searchParams.get('course_id')).toBe('course-1')
    return route.fulfill({ json: [{ id: 'paper-1', title: 'cie-1.pdf', source: 'CIE 1', exam_year: 2025 }] })
  })
  await page.route('**/api/v1/exams/papers/paper-1/questions', (route) => {
    const submitted = route.request().postDataJSON()
    expect(submitted).toMatchObject({
      prompt: 'Explain the omitted printed question.',
      question_number: '2',
      subpart: 'b',
      assessment_type: 'test',
      question_kind: 'main',
      paper_part: 'B',
      marks: 5,
    })
    if (submitted.source_page === 3) return route.fulfill({ status: 422, json: { detail: 'The source page exceeds the retained PDF’s page count' } })
    expect(submitted.source_page).toBe(2)
    const added = { ...firstQuestion, ...submitted, id: 'question-2', source_resource_id: 'paper-1', review_status: 'pending_review' }
    archive = [...archive, added]
    return route.fulfill({ status: 201, json: added })
  })

  await page.goto('/exams?course_id=course-1')
  await page.getByText('Add a missing question', { exact: true }).click()
  await page.getByLabel('Retained paper').selectOption('paper-1')
  const form = page.getByRole('form', { name: 'Missing question' })
  await form.getByLabel('Question text').fill('Explain the omitted printed question.')
  await form.getByLabel('PDF page').fill('3')
  await form.getByLabel('Paper part').selectOption('B')
  await form.getByLabel('Printed question number').fill('2')
  await form.getByLabel('Printed subpart').fill('b')
  await form.getByLabel('Marks').fill('5')
  await form.getByLabel('Evidence type').selectOption('main')
  await form.getByLabel('Assessment type').selectOption('test')
  await form.getByRole('button', { name: 'Add for review' }).click()
  await expect(form.getByRole('alert')).toContainText('exceeds the retained PDF')
  await expect(form.getByLabel('Question text')).toHaveValue('Explain the omitted printed question.')
  await form.getByLabel('PDF page').fill('2')
  await form.getByRole('button', { name: 'Add for review' }).click()
  await expect(page.getByText('Missing question added and awaiting review.')).toBeVisible()
  const row = page.locator('#question-question-2')
  await expect(row.getByText('2(b). Explain the omitted printed question.', { exact: true })).toBeVisible()
  await expect(row.getByRole('button', { name: 'Open original PDF · page 2' })).toBeVisible()
  await expect(form.getByLabel('Question text')).toHaveValue('')
})

test('course actions and deep links retain the selected owned subject', async ({ page }) => {
  await page.addInitScript(() => { localStorage.setItem('access_token', 'test-token'); localStorage.setItem('user', JSON.stringify({ id: 'student', email: 'student@example.com', name: 'Student', role: 'student' })) })
  const courses = [courseFixture, secondCourseFixture]
  const conceptRequests: string[] = []
  const questionRequests: string[] = []
  const frequencyRequests: string[] = []
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: courses }))
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: { program_schemes: [{ code: 'CS', name: 'Computer Science and Engineering', schemes: [2022], aliases: [] }], common_first_year_schemes: [2025] } }))
  await page.route('**/api/v1/concepts?*', (route) => {
    conceptRequests.push(new URL(route.request().url()).searchParams.get('course_id') ?? '')
    return route.fulfill({ json: [] })
  })
  await page.route('**/api/v1/exams/questions?*', (route) => {
    questionRequests.push(new URL(route.request().url()).searchParams.get('course_id') ?? '')
    return route.fulfill({ json: [] })
  })
  await page.route('**/api/v1/exams/frequency?*', (route) => {
    frequencyRequests.push(new URL(route.request().url()).searchParams.get('course_id') ?? '')
    return route.fulfill({ json: emptyFrequency })
  })

  await page.goto('/courses')
  await expect(page.getByRole('heading', { name: 'Data Structures' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Concept map' }).last()).toHaveAttribute('href', '/concepts?course_id=course-2')
  await expect(page.getByRole('link', { name: 'Question papers' }).last()).toHaveAttribute('href', '/exams?course_id=course-2')

  await page.goto('/concepts?course_id=course-2')
  await expect(page.getByLabel('Subject')).toHaveValue('course-2')
  await expect.poll(() => conceptRequests.includes('course-2')).toBe(true)

  await page.goto('/exams?course_id=course-2')
  await expect(page.getByLabel('Subject').first()).toHaveValue('course-2')
  await expect.poll(() => questionRequests.includes('course-2') && frequencyRequests.includes('course-2')).toBe(true)
})
