import { expect, test } from '@playwright/test'
import { firstConcept, firstFrequency, firstQuestion, prepareSyllabusWorkspace } from './fixtures'

test('paper attribution and unit evidence use the same subject and academic filters', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 })
  await prepareSyllabusWorkspace(page)
  const scope = { program_code: 'CS', semester: 3, scheme_year: 2022, source_page: 2 }
  const requests = new Set<string>()
  let tagged = false
  await page.route('**/api/v1/catalog/rvce', (route) => route.fulfill({ json: {
    program_schemes: [{ code: 'CS', name: 'Computer Science', schemes: [2022] }], common_first_year_schemes: [2025],
  } }))
  await page.route('**/api/v1/concepts?*', (route) => route.fulfill({ json: [firstConcept] }))
  await page.route('**/api/v1/exams/papers?*', (route) => route.fulfill({ json: [{
    id: 'pdf', source: 'Test', title: 'CIE.pdf', exam_year: 2024, scopes: tagged ? [scope] : [],
  }] }))
  await page.route('**/api/v1/exams/papers/pdf/scopes**', (route) => {
    if (route.request().method() === 'DELETE') {
      tagged = false
      return route.fulfill({ status: 204 })
    }
    expect(route.request().postDataJSON()).toEqual(scope)
    tagged = true
    return route.fulfill({ json: scope })
  })
  for (const endpoint of ['questions', 'frequency']) {
    await page.route(`**/api/v1/exams/${endpoint}?*`, (route) => {
      const params = new URL(route.request().url()).searchParams
      if (params.get('program_code') === 'CS' && params.get('scheme_year') === '2022'
        && params.get('semester') === '3' && params.get('course_id') === 'course-1') requests.add(endpoint)
      return route.fulfill({ json: endpoint === 'questions' ? [firstQuestion] : { ...firstFrequency,
        units: [{ unit_label: 'I', question_count: 1, total_marks: 10, missing_marks_count: 0, retained_pdf_count: 1 }],
      } })
    })
  }
  await page.goto('/exams?course_id=course-1')
  await page.getByText('Set paper branch, scheme and semester').click()
  await page.getByRole('combobox', { name: 'Retained PDF' }).selectOption('pdf')
  await page.getByLabel('Printed branch').selectOption('CS')
  await page.getByLabel('Printed semester').selectOption('3')
  await page.getByLabel('Printed scheme').selectOption('2022')
  await page.getByLabel('Evidence page').fill('2')
  await page.getByRole('button', { name: 'Save paper scope' }).click()
  await expect(page.getByText('Paper scope saved.')).toBeVisible()
  await page.getByRole('combobox', { name: 'Paper branch' }).selectOption('CS')
  await page.getByLabel('Scheme year').selectOption('2022')
  await page.getByLabel('Paper semester').selectOption('3')
  await expect.poll(() => requests.size).toBe(2)
  await expect(page.getByText('Unit I · 1 question', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Clear paper scope filters' }).click()
  await expect(page.getByLabel('Scheme year')).toHaveValue('')
  await page.getByRole('button', { name: /Remove CS/ }).click()
  await expect(page.getByText('Paper scope removed.')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
})
