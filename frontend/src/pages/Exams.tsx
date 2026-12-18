import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { useLocation } from 'react-router-dom'
import { PrintedQuestion } from '../components/exams/PrintedQuestion'
import { QuestionReviewForm } from '../components/exams/QuestionReviewForm'
import { SourceQuestionForm } from '../components/exams/SourceQuestionForm'
import { PaperScopeEditor } from '../components/exams/PaperScopeEditor'
import { getRvceCatalog, type RvceCatalog } from '../services/rvce'
import { getConcepts } from '../services/concepts'
import { useOwnedCourse } from '../hooks/useOwnedCourse'
import { getExamFrequency, getExamPaperPdf, getExamQuestions, importExamPaperPdf, reviewExamQuestion, type QuestionReviewOptions } from '../services/exams'
import type { Concept, HistoricalFrequency, HistoricalQuestion, HistoricalQuestionEvidence } from '../types'

const initialFilters = { fromYear: '', toYear: '', search: '', topicFilter: '', assessmentFilter: '', formatFilter: '' }
type Filters = typeof initialFilters

/** Keep general archive filters across subjects while discarding subject-specific drafts. */
export function Exams() {
  const selection = useOwnedCourse()
  const [filters, setFilters] = useState(initialFilters)

  /** Update a shared archive filter while keeping the other criteria. */
  function changeFilter(key: keyof Filters, value: string) {
    setFilters((current) => ({ ...current, [key]: value }))
  }
  return <CourseExams key={selection.courseId} {...selection} filters={filters} changeFilter={changeFilter} />
}

/** Import papers and review evidence in a single subject workspace. */
function CourseExams({ courses, courseId, selectCourse, courseError, loading: coursesLoading, filters, changeFilter }:
  ReturnType<typeof useOwnedCourse> & { filters: Filters; changeFilter: (key: keyof Filters, value: string) => void }) {
  const { fromYear, toYear, search, topicFilter, assessmentFilter, formatFilter } = filters
  const { hash } = useLocation()
  const fileInput = useRef<HTMLInputElement>(null)
  const scrolledHash = useRef('')
  const [questions, setQuestions] = useState<HistoricalQuestion[]>([])
  const [concepts, setConcepts] = useState<Concept[]>([])
  const [frequency, setFrequency] = useState<HistoricalFrequency | null>(null)
  const [source, setSource] = useState('University examination')
  const [year, setYear] = useState('')
  const [assessmentType, setAssessmentType] = useState('unknown')
  const [questionFormat, setQuestionFormat] = useState('unknown')
  const [partAIsQuiz, setPartAIsQuiz] = useState(true)
  const [unitFilter, setUnitFilter] = useState('')
  const [program, setProgram] = useState('')
  const [scheme, setScheme] = useState('')
  const [semester, setSemester] = useState('')
  const [catalog, setCatalog] = useState<RvceCatalog | null>(null)
  const [catalogError, setCatalogError] = useState(false)
  const [visibleQuestions, setVisibleQuestions] = useState(100)
  const [file, setFile] = useState<File | null>(null)
  const [refreshVersion, setRefreshVersion] = useState(0)
  const [paperVersion, setPaperVersion] = useState(0)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [importError, setImportError] = useState('')
  const [manualImport, setManualImport] = useState(false)
  const requestSequence = useRef(0)
  const requestedArchiveScope = useRef('')

  /** Keep archive browsing available if the optional catalogue is unavailable. */
  useEffect(() => {
    let active = true
    getRvceCatalog().then((data) => {
      if (!data?.program_schemes || !data.common_first_year_schemes) throw new Error('Missing catalog')
      if (active) setCatalog(data)
    }).catch(() => { if (active) setCatalogError(true) })
    return () => { active = false }
  }, [])

  /** Clear visible archive data and invalidate any response that belongs to an older scope. */
  const invalidateArchiveView = useCallback(() => {
    requestSequence.current += 1
    requestedArchiveScope.current = ''
    setQuestions([])
    setVisibleQuestions(100)
    setFrequency(null)
    setError('')
  }, [])

  /** Refresh the paper archive and aggregate topic-frequency view for active filters. */
  const refresh = useCallback(async () => {
    const filters = {
      year_from: fromYear, year_to: toYear, search, assessment_type: assessmentFilter,
      question_format: formatFilter, topic: topicFilter, unit_label: unitFilter,
      program_code: program, scheme_year: scheme, semester,
    }
    const scope = JSON.stringify([courseId, filters])
    if (requestedArchiveScope.current !== scope) {
      invalidateArchiveView()
      requestedArchiveScope.current = scope
    }
    const requestId = ++requestSequence.current
    setError('')
    if (!courseId) {
      setLoading(false)
      return
    }
    setLoading(true)
    try {
      const [loadedQuestions, loadedFrequency, loadedConcepts] = await Promise.all([
        getExamQuestions(courseId, filters),
        getExamFrequency(courseId, filters),
        getConcepts(courseId),
      ])
      if (requestId !== requestSequence.current) return
      setQuestions(loadedQuestions)
      setFrequency(loadedFrequency)
      setConcepts(loadedConcepts.filter((concept) => concept.review_status === 'verified'))
    } catch (reason) {
      if (requestId === requestSequence.current) {
        setError(reason instanceof Error ? reason.message : 'Unable to load question frequency')
      }
    } finally {
      if (requestId === requestSequence.current) setLoading(false)
    }
  }, [courseId, fromYear, toYear, search, topicFilter, assessmentFilter, formatFilter, unitFilter, program, scheme, semester, invalidateArchiveView])

  /** Reload the archive whenever the subject or filter inputs change. */
  useEffect(() => { void refresh() }, [refresh, refreshVersion])

  /** Reveal linked evidence after the archive arrives, including rows past the first page. */
  useEffect(() => {
    if (!hash.startsWith('#question-') || scrolledHash.current === hash) return
    const index = questions.findIndex((row) => '#question-' + row.id === hash)
    if (index < 0) return
    if (index >= visibleQuestions) {
      setVisibleQuestions(index + 1)
      return
    }
    document.getElementById(hash.slice(1))?.scrollIntoView()
    scrolledHash.current = hash
  }, [hash, questions, visibleQuestions])

  /** Save extracted rows or the supplied first transcription, then refresh the archive. */
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file || !courseId) return
    setBusy(true)
    setImportError('')
    setMessage('')
    try {
      const values = new FormData(event.currentTarget)
      const paperPart = String(values.get('manual_part') ?? '') || null
      const marks = String(values.get('manual_marks') ?? '')
      const firstQuestion = manualImport ? {
        prompt: String(values.get('manual_prompt')).trim(), source_page: Number(values.get('manual_page')),
        question_number: String(values.get('manual_number')).trim(), subpart: String(values.get('manual_subpart') ?? '').trim() || null,
        paper_part: paperPart, question_kind: paperPart === 'A' && partAIsQuiz ? 'quiz' as const : 'main' as const,
        marks: marks === '' ? null : Number(marks), assessment_type: assessmentType,
      } : undefined
      const printedCourseCode = String(values.get('printed_course_code') ?? '').trim()
      const imported = await importExamPaperPdf(courseId, source.trim(), year ? Number(year) : null, file, assessmentType, questionFormat, partAIsQuiz, firstQuestion, printedCourseCode)
      const quizItems = imported.filter((question) => question.question_kind === 'quiz').length
      const mainQuestions = imported.length - quizItems
      setMessage(firstQuestion
        ? `Saved the first question from ${file.name} for review.`
        : `Imported ${mainQuestions} main questions and ${quizItems} quiz items from ${file.name}.`)
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      setYear('')
      setManualImport(false)
      setRefreshVersion((version) => version + 1)
      setPaperVersion((version) => version + 1)
    } catch (reason) {
      setImportError(reason instanceof Error ? reason.message : 'Unable to parse this paper')
    } finally {
      setBusy(false)
    }
  }

  /** Refresh the current archive after a learner transcribes a missed source row. */
  function sourceQuestionAdded() {
    setMessage('Missing question added and awaiting review.')
    setRefreshVersion((version) => version + 1)
  }

  /** Refresh the live filters after saving a decision for the active subject. */
  async function saveQuestionReview(question: HistoricalQuestion, status: 'verified' | 'rejected', options?: QuestionReviewOptions) {
    setMessage('')
    const reviewed = await reviewExamQuestion(question.id, status, options)
    setQuestions((rows) => rows.map((row) => row.id === reviewed.id ? reviewed : row))
    setMessage(status === 'verified' ? 'Question review saved.' : 'Question extraction rejected and excluded from historical evidence.')
    setRefreshVersion((version) => version + 1)
  }

  /** Open the retained original paper at the extracted question's source page. */
  async function openSourcePaper(resourceId: string, page: number | null) {
    const tab = window.open('about:blank', '_blank')
    if (!tab) { setError('Allow pop-ups to open the source PDF.'); return }
    try {
      const blob = await getExamPaperPdf(resourceId)
      const url = URL.createObjectURL(blob)
      tab.location.href = `${url}${page ? `#page=${page}` : ''}`
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
    } catch (reason) {
      tab.close()
      setError(reason instanceof Error ? reason.message : 'Unable to open source paper')
    }
  }

  /** Render source actions even when the question is outside the visible archive rows. */
  function renderEvidence(questions: HistoricalQuestionEvidence[]) {
    return <ul className="exam-evidence-list">{questions.map((question) => {
      const label = `${question.year ?? 'Undated'} · ${question.source_document || question.source}${question.source_page ? ` · p. ${question.source_page}` : ''}`
      const resourceId = question.source_resource_id
      return <li key={question.id}>{resourceId
        ? <button type="button" className="secondary" aria-label={`Open source paper ${label}`} onClick={() => void openSourcePaper(resourceId, question.source_page)}>{label}</button>
        : <small>{label}</small>}
      </li>
    })}</ul>
  }

  /** Return a bounded bar width for the topic count within the current subject. */
  function barWidth(count: number) {
    const maximum = Math.max(...(frequency?.topics.map((topic) => topic.question_count) ?? [1]), 1)
    return `${Math.max(5, (count / maximum) * 100)}%`
  }

  const unitLabels = Array.from(new Set([...concepts]
    .sort((a, b) => (a.unit_sequence ?? Infinity) - (b.unit_sequence ?? Infinity))
    .flatMap((concept) => concept.unit_label ? [concept.unit_label] : [])))
  const repeatedQuestions = frequency?.repeated_questions ?? []
  const schemes = catalog ? Array.from(new Set([...catalog.common_first_year_schemes,
    ...catalog.program_schemes.flatMap((item) => item.schemes)])).sort((a, b) => b - a) : []

  return <main>
    <div className="eyebrow">Past-paper evidence</div>
    <h1>Question frequency</h1>
    <p className="lede">Import subject papers, see which syllabus topics repeat, and track how their frequency changes by year.</p>
    <section className="panel">
      <div className="panel-heading"><div><span className="section-kicker">Add to the question archive</span><h2>Parse a question-paper PDF</h2></div></div>
      <form className="form-grid" onSubmit={submit}>
        <label>Subject<select required value={courseId} onChange={(event) => selectCourse(event.target.value)}>{courses.map((course) => <option key={course.id} value={course.id}>{course.code} · {course.title}</option>)}</select></label>
        <label>Paper / exam name<input required maxLength={240} value={source} onChange={(event) => setSource(event.target.value)} placeholder="2025 Main Examination" /></label>
        <label>Exam year <span>(if printed)</span><input type="number" min="1900" max="2100" value={year} onChange={(event) => setYear(event.target.value)} /></label>
        <label>Assessment type<select value={assessmentType} onChange={(event) => setAssessmentType(event.target.value)}><option value="quiz">Quiz</option><option value="test">Test / CIE</option><option value="see">SEE</option><option value="assignment">Assignment</option><option value="lab">Lab</option><option value="practice">Practice</option><option value="unknown">Unknown</option></select></label>
        <label>Question format<select value={questionFormat} onChange={(event) => setQuestionFormat(event.target.value)}><option value="unknown">Unspecified / mixed</option><option value="objective">Objective</option><option value="short">Short answer</option><option value="long">Long answer</option><option value="numerical">Numerical</option><option value="coding">Coding</option><option value="practical">Practical</option></select></label>
        <label className="checkbox-label"><input type="checkbox" checked={partAIsQuiz} onChange={(event) => setPartAIsQuiz(event.target.checked)} /> Part A is the quiz section</label>
        <label>PDF file<input ref={fileInput} disabled={busy} required type="file" accept="application/pdf,.pdf" onChange={(event) => setFile(event.target.files?.[0] ?? null)} /></label>
        <label className="checkbox-label full-field"><input type="checkbox" checked={manualImport} onChange={(event) => setManualImport(event.target.checked)} /> Enter the first question manually</label>
        {manualImport && <fieldset className="form-grid full-field" disabled={busy}>
          <legend>First printed question</legend>
          <label className="full-field">Question text<textarea name="manual_prompt" required minLength={4} maxLength={20_000} rows={3} /></label>
          <label>PDF page<input name="manual_page" type="number" min={1} step={1} defaultValue={1} required /></label>
          <label>Paper part<select name="manual_part"><option value="">Unspecified</option><option value="A">Part A</option><option value="B">Part B</option><option value="C">Part C</option><option value="D">Part D</option></select></label>
          <label>Printed question number<input name="manual_number" required maxLength={32} /></label>
          <label>Printed subpart<input name="manual_subpart" maxLength={32} /></label>
          <label>Marks<input name="manual_marks" type="number" min={0} max={1000} step="any" /></label>
          <label>Printed course code <span>(if the scan was misread)</span><input name="printed_course_code" maxLength={32} /></label>
          <small className="full-field">This saves the original PDF and this question for review. Add more from the retained paper.</small>
        </fieldset>}
        <small>Printed CIE/SEE and Part A/Part B headings take precedence; the selected metadata is used when the PDF does not declare them. Imported questions remain pending review.</small>
        <button className="primary" type="submit" disabled={!courseId || !file || busy}>{busy ? 'Parsing paper…' : 'Import paper'}</button>
        {importError && <p className="form-error full-field" role="alert">{importError}</p>}
      </form>
      {!coursesLoading && !courseError && !courses.length && <p className="empty-state">Add a subject before importing its papers.</p>}
      {catalogError && <p aria-live="polite">Branch and scheme options are unavailable. Reload to retry.</p>}
      {courseId && <PaperScopeEditor courseId={courseId} catalog={catalog} paperVersion={paperVersion} onOpenPaper={openSourcePaper}
        onSaved={() => { invalidateArchiveView(); setPaperVersion((n) => n + 1); setRefreshVersion((n) => n + 1) }} />}
    </section>

    <section className="panel">
      <div className="panel-heading"><div><span className="section-kicker">Subject analytics</span><h2>{frequency?.mapped_main_question_count ?? 0} mapped main questions · {frequency?.unmapped_main_question_count ?? 0} awaiting a topic · {frequency?.quiz_count ?? 0} quiz items</h2></div><span className="section-kicker">Verified syllabus-topic frequency</span></div>
      <div className="form-grid exam-filters" role="group" aria-label="Question filters">
        <label>Subject<select value={courseId} onChange={(event) => selectCourse(event.target.value)}>{courses.map((course) => <option key={course.id} value={course.id}>{course.code} · {course.title}</option>)}</select></label>
        <label>Paper branch<select disabled={!catalog} value={program} onChange={(event) => setProgram(event.target.value)}>
          <option value="">All branches</option>
          {catalog?.program_schemes.map((item) => <option value={item.code} key={item.code}>{item.code} · {item.name}</option>)}
        </select></label>
        <label>Scheme year<select disabled={!catalog} value={scheme} onChange={(event) => setScheme(event.target.value)}>
          <option value="">All schemes</option>{schemes.map((year) => <option key={year}>{year}</option>)}
        </select></label>
        <label>Paper semester<select value={semester} onChange={(event) => setSemester(event.target.value)}>
          <option value="">All semesters</option>{[1,2,3,4,5,6,7,8].map((n) => <option key={n}>{n}</option>)}
        </select></label>
        <label>From year<input type="number" min="1900" max="2100" value={fromYear} onChange={(event) => changeFilter('fromYear', event.target.value)} placeholder="All years" /></label>
        <label>Through year<input type="number" min="1900" max="2100" value={toYear} onChange={(event) => changeFilter('toYear', event.target.value)} placeholder="Latest" /></label>
        <label>Find in question text<input value={search} onChange={(event) => changeFilter('search', event.target.value)} placeholder="Search the archive" /></label>
        <label>Topic<input value={topicFilter} onChange={(event) => changeFilter('topicFilter', event.target.value)} placeholder="Mapped topic" /></label>
        <label>Syllabus unit<select value={unitFilter} onChange={(event) => setUnitFilter(event.target.value)}><option value="">All units</option>{unitLabels.map((unit) => <option key={unit} value={unit}>Unit {unit}</option>)}</select></label>
        <label>Assessment type<select value={assessmentFilter} onChange={(event) => changeFilter('assessmentFilter', event.target.value)}><option value="">All types</option><option value="quiz">Quiz</option><option value="test">Test / CIE</option><option value="see">SEE</option><option value="assignment">Assignment</option><option value="lab">Lab</option><option value="practice">Practice</option><option value="unknown">Unknown</option></select></label>
        <label>Question format<select value={formatFilter} onChange={(event) => changeFilter('formatFilter', event.target.value)}><option value="">All formats</option><option value="objective">Objective</option><option value="short">Short answer</option><option value="long">Long answer</option><option value="numerical">Numerical</option><option value="coding">Coding</option><option value="practical">Practical</option><option value="unknown">Unknown</option></select></label>
      </div>
      <small>These filters apply to both the searchable archive and the verified frequency evidence.</small>
      {(program || scheme || semester) && <p>Only papers with matching page-backed details appear here. <button type="button" className="secondary" onClick={() => { setProgram(''); setScheme(''); setSemester('') }}>Clear paper scope filters</button></p>}
      {loading && <p aria-live="polite">Updating subject statistics…</p>}
      {Boolean(frequency?.units?.length) && <section aria-label="Verified main questions by unit">
        <h3>Questions by unit</h3>
        <div className="exam-frequency-list">{frequency?.units?.map((unit) => <div className="exam-frequency-row" key={unit.unit_label}>
          <strong>Unit {unit.unit_label} · {unit.question_count} {unit.question_count === 1 ? 'question' : 'questions'}</strong>
          <span>{unit.retained_pdf_count} retained {unit.retained_pdf_count === 1 ? 'PDF' : 'PDFs'} · {unit.total_marks} documented marks · {unit.missing_marks_count} without marks</span>
        </div>)}</div>
      </section>}
      {Boolean(frequency?.mapped_without_unit_count) && <p>{frequency?.mapped_without_unit_count} mapped main questions have no verified unit label.</p>}
      {frequency?.topics.length ? <div className="exam-frequency-list">{frequency.topics.map((topic) => <article className="exam-frequency-row" key={topic.topic_key}>
        <div className="exam-frequency-heading"><strong>{topic.unit_label ? `Unit ${topic.unit_label} · ` : ''}{topic.topic_name}</strong><span>{topic.question_count} question{topic.question_count === 1 ? '' : 's'}{topic.last_seen !== null ? ` · ${topic.last_seen} last asked` : ''}</span></div>
        <div className="exam-frequency-track" aria-label={`${topic.question_count} questions`}><i style={{ width: barWidth(topic.question_count) }} /></div>
        <div className="exam-year-list">{topic.year_counts.map((item) => <span key={item.year}>{item.year}: {item.count}</span>)}{Boolean(topic.undated_count) && <span>Undated: {topic.undated_count}</span>}</div>
        {topic.total_marks > 0 && <small>{topic.total_marks} total documented marks</small>}
        {topic.retained_pdf_count !== undefined && <small>{topic.retained_pdf_count} retained {topic.retained_pdf_count === 1 ? 'PDF' : 'PDFs'} · {topic.missing_marks_count} without marks</small>}
        <details><summary>Source questions</summary>{renderEvidence(topic.supporting_questions)}</details>
      </article>)}</div> : !loading && <p className="empty-state">No verified, concept-mapped main questions match the current filters. Review the extracted rows and assign syllabus topics first.</p>}
    </section>

    <section className="panel">
      <h2>Repeated question wording</h2>
      {repeatedQuestions.length ? <div className="exam-frequency-list">{repeatedQuestions.map((repeat) => <article className="exam-frequency-row" key={repeat.prompt}>
        <p>{repeat.prompt}</p>
        <div className="exam-year-list">{repeat.year_counts.map((item) => <span key={item.year}>{item.year}: {item.count}</span>)}{Boolean(repeat.undated_count) && <span>Undated: {repeat.undated_count}</span>}</div>
        <details><summary>{repeat.question_count} source occurrences</summary>{renderEvidence(repeat.supporting_questions)}</details>
      </article>)}</div> : !loading && <p className="empty-state">No verified main questions with repeated wording match these filters.</p>}
    </section>

    <section className="panel">
      <div className="panel-heading"><div><span className="section-kicker">Searchable records</span><h2>Question archive</h2></div><span className="section-kicker">{Math.min(visibleQuestions, questions.length)} of {questions.length} shown</span></div>
      {courseId && <SourceQuestionForm key={courseId} courseId={courseId} paperVersion={paperVersion} onAdded={sourceQuestionAdded} onOpenPaper={openSourcePaper} />}
      {questions.length ? questions.slice(0, visibleQuestions).map((question) => <article className="roadmap-row" id={`question-${question.id}`} key={question.id}>
        <span className="roadmap-number">{question.exam_year ?? 'Undated'}</span>
        <div><strong>{question.question_number ? `${question.question_number}${question.subpart ? `(${question.subpart})` : ''}. ` : ''}{question.prompt}</strong><p>{question.source_document || question.source} · {question.source_page ? `p. ${question.source_page} · ` : ''}{question.paper_part ? `Part ${question.paper_part} · ` : ''}{question.question_kind === 'quiz' ? 'Quiz item' : 'Main question'} · {question.assessment_type} · {question.question_format}{question.marks !== null ? ` · ${question.marks} marks` : ''}{question.difficulty !== null ? ` · difficulty ${question.difficulty}/5` : ''} · {question.topic_label} · {question.review_status}</p>
          {question.review_status === 'pending_review' && question.mapping_metadata.explanation && <p className="mapping-evidence"><strong>Mapping engine:</strong> {question.mapping_metadata.explanation}{question.mapping_confidence !== null ? ` Best score ${Math.round(question.mapping_confidence * 100)}%.` : ''}{question.mapping_metadata.candidates?.length ? ` Candidates: ${question.mapping_metadata.candidates.slice(0, 3).map((candidate) => `${candidate.name ?? candidate.concept_id}${candidate.score !== undefined ? ` ${Math.round(candidate.score * 100)}%` : ''}`).join(', ')}.` : ''} Review this suggestion against the source before verification.</p>}
          {question.review_status === 'pending_review' && question.mapping_metadata.source_label_inferred && <p className="mapping-evidence">Confirm this reconstructed question number on the original paper before verification.</p>}
          {question.review_status === 'pending_review' && question.mapping_metadata.source_extraction_partial && <p className="mapping-evidence">Check this partial extraction against the original PDF. Fill in the printed question number before verifying an unnumbered row.</p>}
          {question.review_status === 'pending_review' && question.mapping_metadata.source_identity_conflict && <p className="mapping-evidence">Another extracted row uses this printed location. Compare both rows with the original before verification.</p>}
          {question.mapping_metadata.source_visual_required && <p className="mapping-evidence">Check the printed notation, diagram or shared context before using this question.</p>}
          {question.source_resource_id && question.source_page &&
            <PrintedQuestion key={question.id + ':' + question.source_page} id={question.id} cropped={!!question.mapping_metadata.source_box} />}
          {question.source_resource_id && <button className="secondary" type="button" onClick={() => void openSourcePaper(question.source_resource_id!, question.source_page)}>Open original PDF{question.source_page ? ` · page ${question.source_page}` : ''}</button>}
          <QuestionReviewForm key={question.review_status} question={question} concepts={concepts} onReview={(status, options) => saveQuestionReview(question, status, options)} />
        </div>
      </article>) : <p className="empty-state">No questions in the selected archive view.</p>}
      {questions.length > visibleQuestions && <button type="button" className="secondary" onClick={() => setVisibleQuestions((count) => count + 100)}>Show more questions</button>}
    </section>
    {message && <p role="status">{message}</p>}
    {(courseError || error) && <p className="form-error" role="alert">{courseError || error}</p>}
  </main>
}
