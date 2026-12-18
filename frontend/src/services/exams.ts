import { api, apiBlob } from './api'
import type { HistoricalFrequency, HistoricalQuestion, HistoricalRanking } from '../types'

type ExamFilters = {
  program_code: string
  scheme_year: string
  semester: string
  year_from: string
  year_to: string
  search: string
  assessment_type: string
  question_format: string
  topic: string
  unit_label: string
}

/** Serialize exactly the same active filter scope for archive and analytics requests. */
function examQuery(courseId: string, filters: ExamFilters) {
  const params = new URLSearchParams({ course_id: courseId })
  for (const [name, value] of Object.entries(filters)) {
    if (value.trim()) params.set(name, value.trim())
  }
  return params.toString()
}

/** Load course questions in the selected archive scope. */
export const getExamQuestions = (courseId: string, filters: ExamFilters) =>
  api<HistoricalQuestion[]>(`/exams/questions?${examQuery(courseId, filters)}`)

/** Load concept rankings derived from a course's historical question evidence. */
export const getExamRankings = (courseId: string) => api<HistoricalRanking[]>(`/exams/rankings?course_id=${encodeURIComponent(courseId)}`)
/** Load topic counts using the same active evidence filters as the question archive. */
export const getExamFrequency = (courseId: string, filters: ExamFilters) =>
  api<HistoricalFrequency>(`/exams/frequency?${examQuery(courseId, filters)}`)
/** Import paper text and metadata for server-side question parsing. */
export const importExamQuestions = (payload: { course_id: string; source: string; exam_year?: number | null; text: string }) => api<HistoricalQuestion[]>('/exams/import', { method: 'POST', body: JSON.stringify(payload) })

/** Upload a PDF paper for server-side text extraction, parsing, and topic association. */
export const importExamPaperPdf = (courseId: string, source: string, examYear: number | null, file: File, assessmentType: string, questionFormat: string, partAIsQuiz: boolean, firstQuestion?: SourceQuestionInput, printedCourseCode?: string) => {
  const body = new FormData()
  body.append('source', source)
  if (examYear !== null) body.append('exam_year', String(examYear))
  body.append('file', file)
  body.append('assessment_type', assessmentType)
  body.append('question_format', questionFormat)
  body.append('part_a_is_quiz', String(partAIsQuiz))
  if (firstQuestion) body.append('first_question', JSON.stringify(firstQuestion))
  if (firstQuestion && printedCourseCode) body.append('printed_course_code', printedCourseCode)
  return api<HistoricalQuestion[]>(`/exams/import-pdf?course_id=${encodeURIComponent(courseId)}`, { method: 'POST', body })
}

export type QuestionReviewOptions = {
  difficulty?: number
  assessmentType?: string
  questionFormat?: string
  conceptId?: string | null
  corrections?: Partial<Pick<HistoricalQuestion, 'prompt' | 'paper_part' | 'question_kind' | 'question_number' | 'subpart' | 'marks' | 'source_page' | 'difficulty'>>
}

export type PaperScope = { program_code: string; scheme_year: number; semester: number; source_page: number }
export type HistoricalPaper = { id: string; title: string; source: string; exam_year: number | null; scopes?: PaperScope[] }

/** Update one page-backed attribution without replacing any other shared branches. */
export function savePaperScope(id: string, scope: PaperScope) {
  return api<PaperScope>(`/exams/papers/${encodeURIComponent(id)}/scopes`, { method: 'POST', body: JSON.stringify(scope) })
}

/** Remove only the selected attribution while preserving the PDF and all questions. */
export function removePaperScope(id: string, scope: PaperScope) {
  const key = `${encodeURIComponent(scope.program_code)}/${scope.scheme_year}/${scope.semester}`
  return api<void>(`/exams/papers/${encodeURIComponent(id)}/scopes/${key}`, { method: 'DELETE' })
}
export type SourceQuestionInput = Pick<HistoricalQuestion, 'prompt' | 'paper_part' | 'question_kind' | 'subpart' | 'marks' | 'assessment_type'> & {
  question_number: string
  source_page: number
}

/** List retained papers without applying the archive's question filters. */
export const getExamPapers = (courseId: string) => api<HistoricalPaper[]>(`/exams/papers?course_id=${encodeURIComponent(courseId)}`)

/** Save a transcribed row as pending evidence attached to its original paper. */
export const addExamSourceQuestion = (paperId: string, question: SourceQuestionInput) => api<HistoricalQuestion>(
  `/exams/papers/${encodeURIComponent(paperId)}/questions`,
  { method: 'POST', body: JSON.stringify(question) },
)

/** Save the decision, mapping, and any source-field corrections together. */
export const reviewExamQuestion = (questionId: string, status: 'verified' | 'rejected' | 'pending_review', options: QuestionReviewOptions = {}) => {
  const params = new URLSearchParams({ status })
  if (options.difficulty) params.set('difficulty', String(options.difficulty))
  if (options.assessmentType) params.set('assessment_type', options.assessmentType)
  if (options.questionFormat) params.set('question_format', options.questionFormat)
  if (options.conceptId) params.set('concept_id', options.conceptId)
  else if (options.conceptId === null) params.set('clear_concept', 'true')
  return api<HistoricalQuestion>(`/exams/questions/${encodeURIComponent(questionId)}/review?${params.toString()}`, {
    method: 'POST',
    body: options.corrections ? JSON.stringify(options.corrections) : undefined,
  })
}

/** Fetch the printed cell or page for a question as a private PNG. */
export const getExamQuestionPreview = (id: string) => apiBlob(`/exams/questions/${encodeURIComponent(id)}/preview`)

/** Load an authenticated original paper PDF for source-page inspection. */
export const getExamPaperPdf = (resourceId: string) => apiBlob(`/exams/papers/${encodeURIComponent(resourceId)}`)
