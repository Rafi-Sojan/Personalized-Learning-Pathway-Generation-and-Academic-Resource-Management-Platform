import { useEffect, useState, type FormEvent } from 'react'
import { addExamSourceQuestion, getExamPapers, type HistoricalPaper } from '../../services/exams'
import type { HistoricalQuestion } from '../../types'

type SourceQuestionFormProps = {
  courseId: string
  paperVersion: number
  onAdded: (question: HistoricalQuestion) => void
  onOpenPaper: (resourceId: string, page: number | null) => Promise<void>
}

/** Transcribe a row omitted by PDF extraction and send it through ordinary question review. */
export function SourceQuestionForm({ courseId, paperVersion, onAdded, onOpenPaper }: SourceQuestionFormProps) {
  const [open, setOpen] = useState(false)
  const [papers, setPapers] = useState<HistoricalPaper[]>([])
  const [paperId, setPaperId] = useState('')
  const [loadError, setLoadError] = useState('')
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [page, setPage] = useState('')

  /** Refresh the source list only when this editor is open and ignore an obsolete result. */
  useEffect(() => {
    if (!open) return
    let active = true
    setLoading(true)
    setLoadError('')
    getExamPapers(courseId).then((items) => {
      if (active) setPapers(items)
    }).catch((reason) => {
      if (active) setLoadError(reason instanceof Error ? reason.message : 'Unable to load retained papers')
    }).finally(() => {
      if (active) setLoading(false)
    })
    return () => { active = false }
  }, [courseId, open, paperVersion])

  /** Keep the transcription draft for retry after a duplicate or invalid page response. */
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    setSaving(true)
    setSaveError('')
    try {
      const marks = String(values.get('marks') ?? '')
      const question = await addExamSourceQuestion(paperId, {
        prompt: String(values.get('prompt')),
        source_page: Number(page),
        paper_part: String(values.get('paper_part') ?? '') || null,
        question_number: String(values.get('question_number')),
        subpart: String(values.get('subpart') ?? '').trim() || null,
        question_kind: values.get('question_kind') === 'quiz' ? 'quiz' : 'main',
        marks: marks === '' ? null : Number(marks),
        assessment_type: String(values.get('assessment_type')),
      })
      form.reset()
      setPage('')
      onAdded(question)
    } catch (reason) {
      setSaveError(reason instanceof Error ? reason.message : 'Unable to add the missing question')
    } finally {
      setSaving(false)
    }
  }

  const hasSelectedPaper = papers.some((paper) => paper.id === paperId)
  return <details className="question-review" onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Add a missing question</summary>
    {loading && <p role="status">Loading retained papers…</p>}
    {loadError && <p className="form-error" role="alert">{loadError}</p>}
    {!loading && !loadError && papers.length === 0 && <p>Import a question-paper PDF to add a missing question.</p>}
    {papers.length > 0 && <div className="form-grid">
      <label>Retained paper<select value={paperId} disabled={saving || loading} onChange={(event) => {
        setPaperId(event.target.value)
        setPage('')
        setSaveError('')
      }}>
        <option value="">Select a paper</option>
        {papers.map((paper) => <option value={paper.id} key={paper.id}>{paper.title} · {paper.source} · {paper.exam_year ?? 'Undated'}</option>)}
      </select></label>
      {hasSelectedPaper && <div><button className="secondary" type="button" onClick={() => void onOpenPaper(paperId, Number(page) || null)}>Open selected PDF{page ? ` · page ${page}` : ''}</button></div>}
    </div>}
    {hasSelectedPaper && <form key={paperId} aria-label="Missing question" onSubmit={submit}>
      <fieldset className="form-grid" disabled={saving || loading}>
        <label className="full-field">Question text<textarea name="prompt" rows={3} required minLength={4} maxLength={20_000} /></label>
        <label>PDF page<input name="source_page" type="number" min={1} step={1} required value={page} onChange={(event) => setPage(event.target.value)} /></label>
        <label>Paper part<select name="paper_part"><option value="">Unspecified</option><option value="A">Part A</option><option value="B">Part B</option><option value="C">Part C</option><option value="D">Part D</option></select></label>
        <label>Printed question number<input name="question_number" required maxLength={32} /></label>
        <label>Printed subpart<input name="subpart" maxLength={32} /></label>
        <label>Marks<input name="marks" type="number" min={0} max={1000} step="any" placeholder="Unknown" /></label>
        <label>Evidence type<select required name="question_kind"><option value="">Select a type</option><option value="main">Main question</option><option value="quiz">Quiz item</option></select></label>
        <label>Assessment type<select required name="assessment_type">
          <option value="">Select an assessment</option><option value="test">Test / CIE</option><option value="see">SEE</option><option value="quiz">Quiz</option>
          <option value="assignment">Assignment</option><option value="lab">Lab</option><option value="practice">Practice</option><option value="unknown">Unknown</option>
        </select></label>
      </fieldset>
      {saveError && <p className="form-error" role="alert">{saveError}</p>}
      <button className="secondary" type="submit" disabled={saving || loading}>{saving ? 'Saving…' : 'Add for review'}</button>
    </form>}
  </details>
}
