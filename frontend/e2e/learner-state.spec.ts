import { expect, test, type Page } from '@playwright/test'
import { courseFixture, secondCourseFixture, emptyFrequency, firstQuestion, prepareSyllabusWorkspace } from './fixtures'

const pdf = { name: 'subject.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4') }
const session = {
  id: 'session-1', course_id: 'course-2', course_code: 'CS201', course_title: 'Data Structures',
  concept_id: 'concept-2', concept_name: 'Linked lists', scheduled_date: '2030-10-01', minutes: 30,
  status: 'planned', reason: 'Review the syllabus topic', activity_type: 'practice', modality: 'tutorial',
  unit_label: 'II', source_page: 2, assessment_scope: 'both', syllabus_version_id: 'version-2',
  evidence_question_ids: ['linked-row'],
}
const plan = {
  id: 'plan-1', scope_type: 'course', course_id: 'course-2', mode: 'full_term', start_date: '2030-10-01',
  target_date: '2030-10-02', daily_minutes: 30, revision_minutes: 0, unavailable_weekdays: [],
  program_code: 'CS', scheme_year: 2022, semester: 3, items: [session],
}

test.beforeEach(async ({ page }) => {
  await page.route('**/api/v1/**', (route) => route.abort())
  await prepareSyllabusWorkspace(page)
  await page.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture, secondCourseFixture] }))
})

test('syllabus responses and selected uploads stay with their subject', async ({ page }) => {
  let pauseRefresh = false
  const release = Promise.withResolvers<void>()
  const started = Promise.withResolvers<void>()
  await page.route('**/api/v1/syllabus/sources?*', async (route) => {
    const first = new URL(route.request().url()).searchParams.get('course_id') === 'course-1'
    if (first && pauseRefresh) {
      started.resolve()
      await release.promise
    }
    await route.fulfill({ json: [{ id: first ? 'first' : 'second', title: first ? 'Original syllabus' : 'Next syllabus', processing_status: 'processed' }] })
  })
  await page.goto('/syllabus?course_id=course-1')
  await expect(page.getByRole('heading', { name: 'Original syllabus' })).toBeVisible()
  await page.getByLabel('PDF copy').setInputFiles(pdf)
  pauseRefresh = true
  await page.getByRole('button', { name: 'Refresh status' }).click()
  await started.promise
  await page.getByLabel('Subject').selectOption('course-2')
  await expect(page.getByRole('heading', { name: 'Next syllabus' })).toBeVisible()
  const staleResponse = page.waitForResponse('**/syllabus/sources?course_id=course-1')
  release.resolve()
  await staleResponse
  await expect(page.getByLabel('PDF copy')).toHaveValue('')
  await expect(page.getByRole('heading', { name: 'Original syllabus' })).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Next syllabus' })).toBeVisible()
})

test('untouched unknown unit workload survives profile verification', async ({ page }) => {
  const profile = { available: true, syllabus_version_id: 'version-1', status: 'pending_review', review_notes: '',
    profile: { course_codes: ['CS101'], course_type: 'theory', category: null, credit_allocation: { lecture: 1, tutorial: 0, practical: 0 },
      modality_hours: { lecture: 10, tutorial: 0, practical: 0, experiential: 0 }, course_outcomes: [], assessment_components: [],
      assessment_format: 'unknown', cie_marks: null, see_marks: null, issues: [],
      units: ['I', 'II'].map((label, index) => ({ label, sequence: index + 1, title: label, hours: null, assessment_scope: 'both', source_page: 3 })) } }
  await page.route('**/syllabus/profile?*', (route) => route.fulfill({ json: profile }))
  await page.route('**/syllabus/profile/version-1/review', (route) => route.fulfill({ json: { ...profile, status: 'verified' } }))
  await page.goto('/syllabus?course_id=course-1')
  await page.getByLabel('Hours for unit II', { exact: true }).fill('0')
  const request = page.waitForRequest('**/syllabus/profile/version-1/review')
  await page.getByRole('button', { name: 'Verify profile' }).click()
  expect((await request).postDataJSON().unit_hours).toEqual({ II: 0 })
  await expect(page.getByLabel('Hours for unit I', { exact: true })).toHaveValue('')
})

test('paper import drafts clear on a subject change and on successful upload', async ({ page }) => {
  await mockArchive(page)
  await page.route('**/api/v1/exams/import-pdf?*', (route) => route.fulfill({ json: [firstQuestion] }))
  await page.goto('/exams?course_id=course-1')
  await page.getByLabel('PDF file').setInputFiles(pdf)
  await page.getByLabel('Exam year').fill('2021')
  await page.getByLabel('Subject').last().selectOption('course-2')
  await expect(page.getByLabel('PDF file')).toHaveValue('')
  await expect(page.getByLabel('Exam year')).toHaveValue('')
  await page.getByLabel('PDF file').setInputFiles(pdf)
  await page.getByRole('button', { name: 'Import paper' }).click()
  await expect(page.getByRole('status')).toContainText('Imported')
  await expect(page.getByLabel('PDF file')).toHaveValue('')
})

test('a catalog outage leaves owned subjects accessible', async ({ page }) => {
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ status: 503, json: { detail: 'Catalog offline' } }))
  await page.goto('/courses')
  await expect(page.getByRole('alert')).toContainText('Catalog offline')
  await expect(page.getByRole('heading', { name: 'Data Structures' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Add subject' })).toBeDisabled()
})

/** Serve subject archive requests without using a running backend. */
async function mockArchive(page: Page) {
  await page.route('**/api/v1/exams/questions?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/exams/frequency?*', (route) => route.fulfill({ json: emptyFrequency }))
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [] }))
}

test('roadmap evidence opens its own subject and an archive row beyond the first hundred', async ({ page }) => {
  await mockArchive(page)
  const rows = Array.from({ length: 101 }, (_, i) => ({ ...firstQuestion, course_id: 'course-2',
    id: i === 100 ? 'linked-row' : String(i), prompt: 'Archived question ' + i }))
  await page.route('**/api/v1/exams/questions?course_id=course-2', (route) => route.fulfill({ json: rows }))
  await page.route('**/api/v1/roadmap/active', (route) => route.fulfill({ json: plan }))
  await page.goto('/roadmap')
  await page.getByRole('link', { name: 'question 1' }).click()
  await expect(page.getByLabel('Subject').first()).toHaveValue('course-2')
  await expect(page.locator('#question-linked-row')).toBeInViewport()
})

test('dashboard shows pending sessions from the saved active plan', async ({ page }) => {
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/roadmap?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/v1/roadmap/active', (route) => route.fulfill({ json: { ...plan, items: [
    { ...session, id: 'done', concept_name: 'Completed topic', status: 'completed' },
    { ...session, id: 'skip', concept_name: 'Skipped topic', status: 'skipped' }, session,
  ] } }))
  await page.goto('/')
  await expect(page.getByText('Linked lists', { exact: true })).toBeVisible()
  await expect(page.getByText('Completed topic')).toHaveCount(0)
  await expect(page.getByText('Skipped topic')).toHaveCount(0)
})

test('roadmap restore finishes before the learner can generate a replacement', async ({ page }) => {
  const release = Promise.withResolvers<void>()
  await page.route('**/api/v1/roadmap/active', async (route) => {
    await release.promise
    await route.fulfill({ json: plan })
  })
  await page.goto('/roadmap')
  const generate = page.getByRole('button', { name: 'Generate plan' })
  try {
    await expect(generate).toBeDisabled()
  } finally {
    release.resolve()
  }
  await expect(page.getByRole('combobox', { name: /^Subject/ })).toHaveValue('course-2')
  await expect(generate).toBeEnabled()
})

test('a roadmap course-list failure is visible to the learner', async ({ page }) => {
  await page.route('**/api/v1/courses', (route) => route.fulfill({ status: 503, json: { detail: 'Subjects unavailable' } }))
  await page.route('**/api/v1/roadmap/active', (route) => route.fulfill({ json: null }))
  await page.goto('/roadmap')
  await expect(page.getByRole('alert')).toContainText('Subjects unavailable')
})

test('the collapsed mobile menu stays out of keyboard focus and closes after opening the profile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/account')
  const menu = page.getByRole('button', { name: 'Open navigation' })
  await expect(menu).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(menu).toBeFocused()
  await page.keyboard.press('Enter')
  await page.getByRole('link', { name: /Privacy and sign out/ }).click()
  await expect(page.getByRole('navigation', { name: 'Primary navigation' })).toBeHidden()
})

test('unknown signed-in routes offer a working page', async ({ page }) => {
  await page.goto('/old-bookmark')
  await expect(page.getByRole('main')).toBeVisible()
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
})

test('successful account deletion clears cached learner details', async ({ page }) => {
  await page.route('**/api/v1/auth/delete', (route) => route.fulfill({ status: 204 }))
  await page.goto('/account')
  await page.getByLabel('Account email').fill('student@example.com')
  await page.getByRole('button', { name: 'Delete account' }).click()
  await expect(page).toHaveURL(/\/login$/)
  expect(await page.evaluate(() => [localStorage.getItem('access_token'), localStorage.getItem('user')])).toEqual([null, null])
})

test('pending session updates keep each affected row locked', async ({ page }) => {
  const other = { ...session, id: 'session-2', concept_name: 'Queue operations' }
  await page.route('**/api/v1/roadmap/active', (route) => route.fulfill({ json: { ...plan, items: [session, other] } }))
  const release = Promise.withResolvers<void>()
  await page.route('**/api/v1/roadmap/items/session-1', async (route) => {
    await release.promise
    await route.fulfill({ json: { id: 'session-1', status: 'completed' } })
  })
  await page.route('**/api/v1/roadmap/items/session-2', (route) => route.fulfill({ json: { id: 'session-2', status: 'skipped' } }))
  await page.goto('/roadmap')
  const first = page.locator('.roadmap-session').filter({ hasText: 'Linked lists' })
  const second = page.locator('.roadmap-session').filter({ hasText: 'Queue operations' })
  await first.getByRole('button', { name: 'Mark complete' }).click()
  await second.getByRole('button', { name: 'Skip' }).click()
  await expect(second.getByRole('button', { name: 'Restore' })).toBeVisible()
  try {
    await expect(first.getByRole('button', { name: 'Skip' })).toBeDisabled()
  } finally {
    release.resolve()
  }
  await expect(first.getByRole('button', { name: 'Reopen' })).toBeVisible()
})

test('legacy syllabus links keep the requested owned subject', async ({ page }) => {
  await page.goto('/resources?course_id=course-2')
  await expect(page.getByLabel('Subject')).toHaveValue('course-2')
  await expect(page).toHaveURL(/\/syllabus\?course_id=course-2$/)
})

test('an enrollment link belongs only to the semester that was added', async ({ page }) => {
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: { program_schemes: [
    { code: 'CS', name: 'Computer Science', schemes: [2022] }], common_first_year_schemes: [2022] } }))
  await page.route('**/api/v1/catalog/rvce/courses?*', (route) => route.fulfill({ json:
    new URL(route.request().url()).searchParams.get('semester') === '1' ? [{
      id: 'catalog-1', course_code: 'CS101', title: 'Python', credits: 3, source_filename: 'catalog.pdf', source_page: 2,
    }] : [] }))
  await page.route('**/api/v1/catalog/rvce/enroll', (route) => route.fulfill({ json: { created: 1, existing: 0, course_ids: ['course-1'] } }))
  await page.goto('/rvce')
  await page.getByRole('button', { name: 'Add 1 verified subject' }).click()
  await expect(page.getByRole('link', { name: 'Add syllabus copies' })).toBeVisible()
  await page.getByLabel('Semester').selectOption('3')
  await expect(page.getByRole('button', { name: 'Add 0 verified subjects' })).toBeDisabled()
  await expect(page.getByRole('link', { name: 'Add syllabus copies' })).toHaveCount(0)
})

test('signing out closes the learner workspace in other open tabs', async ({ page, context }) => {
  await page.goto('/account')
  const secondTab = await context.newPage()
  await secondTab.goto('/account')
  await page.route('**/api/v1/auth/logout', (route) => route.fulfill({ status: 204 }))
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(secondTab.getByRole('heading', { name: /welcome back/i })).toBeVisible()
})

test('a delayed expired-session response does not sign out the replacement session', async ({ page, context }) => {
  const started = Promise.withResolvers<void>()
  const release = Promise.withResolvers<void>()
  await page.route('**/api/v1/auth/export', async (route) => {
    started.resolve()
    await release.promise
    await route.fulfill({ status: 401, json: { detail: 'Session expired' } })
  })
  await page.goto('/account')
  await page.getByRole('button', { name: 'Download export' }).click()
  await started.promise
  const other = await context.newPage()
  await other.goto('/account')
  await other.evaluate(() => localStorage.setItem('access_token', 'replacement-token'))
  const response = page.waitForResponse('**/api/v1/auth/export')
  release.resolve()
  await Promise.race([(await response).finished(), page.waitForURL('**/login')])
  await expect.poll(() => other.evaluate(() => localStorage.getItem('access_token'))).toBe('replacement-token')
  await expect(page.getByRole('heading', { name: 'Account settings' })).toBeVisible()
})

test('a failed optional upload retains its subject even when the list refresh also fails', async ({ page }) => {
  let created = false
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: {
    program_schemes: [{ code: 'CS', name: 'Computer Science', schemes: [2022] }], common_first_year_schemes: [2022],
  } }))
  await page.route('**/api/v1/courses', (route) => {
    if (route.request().method() === 'POST') {
      created = true
      return route.fulfill({ status: 201, json: courseFixture })
    }
    return created ? route.fulfill({ status: 503, json: { detail: 'List offline' } }) : route.fulfill({ json: [] })
  })
  await page.route('**/api/v1/syllabus/sources/upload?*', (route) => route.fulfill({ status: 503, json: { detail: 'Storage offline' } }))
  await page.goto('/courses')
  await page.getByLabel('Subject code').fill('CS101')
  await page.getByLabel('Subject title').fill('Python')
  await page.getByLabel('Syllabus PDF').setInputFiles(pdf)
  await page.getByRole('button', { name: 'Add subject and syllabus' }).click()
  await expect(page.getByText(/Storage offline/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Python' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Open the created subject' })).toHaveAttribute('href', '/syllabus?course_id=course-1')
})

test('sign-in preserves a bookmarked learner destination after a retry', async ({ page }) => {
  // Open a fresh tab before the workspace fixture has populated browser storage.
  const anonymous = await page.context().newPage()
  await anonymous.route('**/api/v1/**', (route) => route.abort())
  await anonymous.route('**/api/v1/courses', (route) => route.fulfill({ json: [courseFixture, secondCourseFixture] }))
  await anonymous.route('**/api/v1/auth/login', (route) => route.request().postDataJSON().password === 'first-attempt'
    ? route.fulfill({ status: 401, json: { detail: 'Invalid credentials' } })
    : route.fulfill({ json: { access_token: 'new-token', user: { id: 'student', name: 'Student', role: 'student' } } }))
  await anonymous.goto('/syllabus?course_id=course-2')
  await anonymous.getByLabel('Email').fill('student@example.com')
  await anonymous.getByLabel('Password').fill('first-attempt')
  await anonymous.getByRole('button', { name: 'Sign in' }).click()
  await expect(anonymous.getByRole('alert')).toHaveText('Invalid credentials')
  await anonymous.getByLabel('Password').fill('second-attempt')
  await anonymous.getByRole('button', { name: 'Sign in' }).click()
  await expect(anonymous).toHaveURL(/\/syllabus\?course_id=course-2$/)
  await expect(anonymous.getByLabel('Subject')).toHaveValue('course-2')
})
