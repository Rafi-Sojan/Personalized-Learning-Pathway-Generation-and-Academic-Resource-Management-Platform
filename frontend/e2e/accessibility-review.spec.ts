import { expect, test, type Page } from '@playwright/test'
import { courseFixture, firstConcept, prepareSyllabusWorkspace, secondCourseFixture } from './fixtures'

const longTitle = 'Applied Mathematics ' + 'A'.repeat(90)

test.beforeEach(async ({ page }) => {
  await page.route('https://**', (route) => route.abort())
  await page.route('**/api/v1/**', (route) => route.abort())
  await prepareSyllabusWorkspace(page)
  await page.route('**/api/v1/courses', (route) => route.fulfill({
    json: [{ ...courseFixture, title: longTitle }, secondCourseFixture],
  }))
})

/** Check both document reflow and actual control bounds so clipping cannot hide failures. */
async function expectReflow(page: Page) {
  expect(await page.evaluate(() => {
    const width = document.documentElement.clientWidth
    const issues = document.documentElement.scrollWidth > width ? ['document'] : []
    for (const field of document.querySelectorAll('main input, main button, main select, main textarea')) {
      const rect = field.getBoundingClientRect()
      if (rect.left < 0 || rect.right > width + 1) issues.push(field.outerHTML.slice(0, 80))
    }
    return issues
  })).toEqual([])
}

test('short mobile navigation keeps focus inside, restores it and releases the workspace on resize', async ({ page }) => {
  await page.setViewportSize({ width: 568, height: 320 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/syllabus')
  const open = page.getByRole('button', { name: 'Open navigation' })
  await expect(open).toBeVisible()
  await page.keyboard.press('Tab')
  await expect(open).toBeFocused()
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog', { name: 'Workspace navigation' })
  const close = dialog.getByRole('button', { name: 'Close navigation' })
  await expect(close).toBeFocused()
  await expect(dialog).toHaveCSS('transition-duration', '0s')
  // Native inert blocks even scripted focus. Role matching alone cannot verify that.
  await page.locator('.avatar').evaluate((link) => link.focus())
  await expect(close).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  const profile = dialog.getByRole('link', { name: /Privacy and sign out/ })
  await expect(profile).toBeFocused()
  await expect(profile).toBeInViewport()
  await page.keyboard.press('Tab')
  await expect(close).toBeFocused()
  await expect(close).toBeInViewport()
  await page.keyboard.press('Escape')
  await expect(open).toBeFocused()
  await expect(open).toHaveAttribute('aria-expanded', 'false')
  await page.keyboard.press('Enter')
  await expect(close).toBeFocused()
  await page.setViewportSize({ width: 1024, height: 700 })
  await expect(page.getByRole('main')).toBeVisible()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  const account = page.getByRole('link', { name: 'Open account' })
  await account.focus()
  await expect(account).toBeFocused()
})

test('desktop skip link bypasses navigation and identifies the current route', async ({ page }) => {
  await page.goto('/syllabus')
  const subject = page.getByRole('combobox', { name: 'Subject' })
  await expect(subject).toHaveValue(courseFixture.id)
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to main content' })).toBeFocused()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  await expect(subject).toBeFocused()
  await expect(page.getByRole('link', { name: 'Syllabus copies' })).toHaveAttribute('aria-current', 'page')
  await expect(page).toHaveTitle(/Syllabus copies/)
})

test('320px subject and syllabus forms reflow and a failed PDF can be retried by keyboard', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 })
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: {
    program_schemes: [{ code: 'CS', name: 'Computer Science and Engineering', schemes: [2022] }],
    common_first_year_schemes: [2025],
  } }))
  await page.goto('/courses')
  await expect(page.getByLabel('RVCE branch')).toHaveValue('CS')
  await expect(page.getByRole('heading', { name: longTitle })).toBeVisible()
  await expectReflow(page)
  await page.getByRole('link', { name: 'Add syllabus' }).first().click()
  const subject = page.getByRole('combobox', { name: 'Subject' })
  await expect(subject).toHaveValue(courseFixture.id)
  await expectReflow(page)
  await subject.focus()
  await page.keyboard.press('ArrowDown')
  await expect(subject).toHaveValue(secondCourseFixture.id)
  await expect(subject).toBeFocused()
  await page.keyboard.press('Tab')
  const pdf = page.getByLabel('PDF copy')
  await expect(pdf).toBeFocused()
  await pdf.setInputFiles({ name: 'unit.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4') })
  let attempts = 0
  await page.route('**/api/v1/syllabus/sources/upload?*', (route) => ++attempts === 1
    ? route.fulfill({ status: 503, json: { detail: 'Upload interrupted' } })
    : route.fulfill({ json: { id: 'source-1' } }))
  await page.keyboard.press('Tab')
  const store = page.getByRole('button', { name: 'Store syllabus copy' })
  await expect(store).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('alert')).toContainText('Upload interrupted')
  await expect(pdf).toHaveValue(/unit\.pdf$/)
  await expect(store).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('status')).toContainText('Syllabus copy stored')
  await expect(pdf).toHaveValue('')
  await expect(page.getByRole('alert')).toHaveCount(0)
})

test('concept list exposes relationships and missing evidence without navigating the diagram', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 })
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [
    firstConcept,
    { ...firstConcept, id: 'child', name: 'Assignment', parent_concept_id: firstConcept.id,
      prerequisites: [firstConcept.id], source_page: null, review_status: 'pending_review' },
  ] }))
  await page.goto('/concepts')
  const toggle = page.getByRole('button', { name: 'List view' })
  await toggle.press('Enter')
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  const topics = page.getByRole('list', { name: 'Syllabus topics' })
  await expect(topics).toContainText('Unit I')
  await expect(topics).toContainText('PDF page 1')
  const child = topics.getByRole('listitem').filter({ hasText: 'Assignment' })
  await expect(child).toContainText('Page unavailable')
  await expect(child).toContainText('pending review')
  await expect(child).toContainText('Subtopic of Python variables')
  await expect(child).toContainText('Prerequisites: Python variables')
  await expectReflow(page)
})

test('semester choices and full weekday names precede generation in keyboard order', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 })
  await page.route('**/api/v1/roadmap/active', (route) => route.fulfill({ json: null }))
  await page.goto('/roadmap')
  await expect(page.getByLabel('Plan scope')).toBeEnabled()
  await expectReflow(page)
  await page.getByLabel('Plan scope').selectOption('semester')
  const chosen = page.getByRole('checkbox', { name: /Data Structures/ })
  await chosen.press('Space')
  await expect(chosen).toBeChecked()
  await page.keyboard.press('Tab')
  await expect(page.getByRole('checkbox', { name: 'Monday' })).toBeFocused()
  await page.getByRole('checkbox', { name: 'Sunday' }).press('Space')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('button', { name: 'Generate plan' })).toBeFocused()
  await expectReflow(page)
})
