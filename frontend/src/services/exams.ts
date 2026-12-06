import { api } from './api'
import { apiBlob } from './api'
import type { HistoricalFrequency, HistoricalQuestion, HistoricalRanking } from '../types'

/** Load course questions with optional year and keyword filters. */
export const getExamQuestions = (courseId: string, yearFrom?: number, yearTo?: number, search?: string, assessmentType?: string, questionFormat?: string, topic?: string) => {
  const params = new URLSearchParams({ course_id: courseId })
  if (yearFrom) params.set('year_from', String(yearFrom))
  if (yearTo) params.set('year_to', String(yearTo))
  if (search) params.set('search', search)
  if (assessmentType) params.set('assessment_type', assessmentType)
  if (questionFormat) params.set('question_format', questionFormat)
  if (topic) params.set('topic', topic)
  return api<HistoricalQuestion[]>(`/exams/questions?${params.toString()}`)
}
/** Load concept rankings derived from a course's historical question evidence. */
export const getExamRankings = (courseId: string) => api<HistoricalRanking[]>(`/exams/rankings?course_id=${encodeURIComponent(courseId)}`)
/** Load topic counts using the same active evidence filters as the question archive. */
export const getExamFrequency = (courseId: string, yearFrom?: number, yearTo?: number, search?: string, assessmentType?: string, questionFormat?: string, topic?: string) => {
  const params = new URLSearchParams({ course_id: courseId })
  if (yearFrom) params.set('year_from', String(yearFrom))
  if (yearTo) params.set('year_to', String(yearTo))
  if (search) params.set('search', search)
  if (assessmentType) params.set('assessment_type', assessmentType)
  if (questionFormat) params.set('question_format', questionFormat)
  if (topic) params.set('topic', topic)
  return api<HistoricalFrequency>(`/exams/frequency?${params.toString()}`)
}
/** Import paper text and metadata for server-side question parsing. */
export const importExamQuestions = (payload: { course_id: string; source: string; exam_year: number; text: string }) => api<HistoricalQuestion[]>('/exams/import', { method: 'POST', body: JSON.stringify(payload) })

/** Upload a PDF paper for server-side text extraction, parsing, and topic association. */
export const importExamPaperPdf = (courseId: string, source: string, examYear: number, file: File, assessmentType: string, questionFormat: string, partAIsQuiz: boolean) => {
  const body = new FormData()
  body.append('source', source)
  body.append('exam_year', String(examYear))
  body.append('file', file)
  body.append('assessment_type', assessmentType)
  body.append('question_format', questionFormat)
  body.append('part_a_is_quiz', String(partAIsQuiz))
  return api<HistoricalQuestion[]>(`/exams/import-pdf?course_id=${encodeURIComponent(courseId)}`, { method: 'POST', body })
}

export type QuestionReviewOptions = {
  difficulty?: number
  assessmentType?: string
  questionFormat?: string
  conceptId?: string | null
  corrections?: Partial<Pick<HistoricalQuestion, 'prompt' | 'paper_part' | 'question_kind' | 'question_number' | 'subpart' | 'marks' | 'source_page' | 'difficulty'>>
}

export type HistoricalPaper = { id: string; title: string; source: string; exam_year: number }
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

/** Load an authenticated original paper PDF for source-page inspection. */
export const getExamPaperPdf = (resourceId: string) => apiBlob(`/exams/papers/${encodeURIComponent(resourceId)}`)
