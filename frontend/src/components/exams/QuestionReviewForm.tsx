import { useState, type FormEvent } from 'react'
import type { QuestionReviewOptions } from '../../services/exams'
import type { Concept, HistoricalQuestion } from '../../types'

type QuestionReviewFormProps = {
  question: HistoricalQuestion
  concepts: Concept[]
  onReview: (status: 'verified' | 'rejected', options?: QuestionReviewOptions) => Promise<void>
}

const paperParts = ['A', 'B', 'C', 'D']

/** Review the extracted row against its source and submit only the changed source fields. */
export function QuestionReviewForm({ question, concepts, onReview }: QuestionReviewFormProps) {
  const [conceptId, setConceptId] = useState(question.concept_id ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  /** Keep the draft available if validation or saving fails. */
  async function save(status: 'verified' | 'rejected', options?: QuestionReviewOptions) {
    setSaving(true)
    setError('')
    try {
      await onReview(status, options)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save question review')
    } finally {
      setSaving(false)
    }
  }

  /** Convert empty editable fields to explicit clears and leave untouched values out of the correction. */
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const prompt = String(values.get('prompt')).trim()
    const marks = values.get('marks')
    const page = values.get('source_page')
    const difficulty = values.get('difficulty')
    const proposed = {
      prompt,
      paper_part: String(values.get('paper_part') ?? '') || null,
      question_kind: values.get('question_kind') === 'quiz' ? 'quiz' as const : 'main' as const,
      question_number: String(values.get('question_number') ?? '').trim() || null,
      subpart: String(values.get('subpart') ?? '').trim() || null,
      marks: marks === '' ? null : Number(marks),
      source_page: page === null ? question.source_page : page === '' ? null : Number(page),
      difficulty: difficulty ? Number(difficulty) : null,
    }
    const corrections = Object.fromEntries(
      (Object.keys(proposed) as (keyof typeof proposed)[])
        .filter((name) => proposed[name] !== question[name])
        .map((name) => [name, proposed[name]]),
    )
    const selectedConcept = concepts.some((concept) => concept.id === conceptId) ? conceptId : null
    void save('verified', {
      corrections,
      conceptId: selectedConcept,
      assessmentType: String(values.get('assessment_type')),
      questionFormat: String(values.get('question_format')),
    })
  }

  return <details className="question-review">
    <summary>{question.review_status === 'pending_review' ? 'Review extracted question' : 'Review again'}</summary>
    <form onSubmit={submit}>
      <fieldset className="form-grid" disabled={saving}>
        <label className="full-field">Question text
          <textarea name="prompt" aria-label="Question text" rows={4} required minLength={4} maxLength={20_000} defaultValue={question.prompt} onChange={() => setConceptId('')} />
        </label>
        <label>Paper part<select name="paper_part" defaultValue={question.paper_part ?? ''}>
          <option value="">Unspecified</option>
          {question.paper_part && !paperParts.includes(question.paper_part) && <option value={question.paper_part}>{question.paper_part}</option>}
          {paperParts.map((part) => <option value={part} key={part}>Part {part}</option>)}
        </select></label>
        <label>Evidence type<select name="question_kind" defaultValue={question.question_kind}><option value="main">Main question</option><option value="quiz">Quiz item</option></select></label>
        <label>Printed question number<input name="question_number" maxLength={32} defaultValue={question.question_number ?? ''} /></label>
        <label>Printed subpart<input name="subpart" maxLength={32} defaultValue={question.subpart ?? ''} /></label>
        <label>Marks<input name="marks" type="number" min={0} max={1000} step="any" placeholder="Unknown" defaultValue={question.marks ?? ''} /></label>
        {question.source_resource_id && <label>PDF page<input name="source_page" type="number" min={1} step={1} defaultValue={question.source_page ?? ''} /></label>}
        <label>Syllabus concept<select value={conceptId} onChange={(event) => setConceptId(event.target.value)}>
          <option value="">Unmapped</option>
          {concepts.map((concept) => <option value={concept.id} key={concept.id}>{concept.unit_label ? `${concept.unit_label} · ` : ''}{concept.name}</option>)}
        </select></label>
        <label>Assessment type<select name="assessment_type" defaultValue={question.assessment_type}>
          <option value="quiz">Quiz</option><option value="test">Test / CIE</option><option value="see">SEE</option><option value="assignment">Assignment</option><option value="lab">Lab</option><option value="practice">Practice</option><option value="unknown">Unknown</option>
        </select></label>
        <label>Question format<select name="question_format" defaultValue={question.question_format}>
          <option value="unknown">Unknown / mixed</option><option value="objective">Objective</option><option value="short">Short answer</option><option value="long">Long answer</option><option value="numerical">Numerical</option><option value="coding">Coding</option><option value="practical">Practical</option>
        </select></label>
        <label>Difficulty, if reviewed<select name="difficulty" defaultValue={question.difficulty ?? ''}>
          <option value="">Unrated</option><option value="1">1 · Very easy</option><option value="2">2 · Easy</option><option value="3">3 · Moderate</option><option value="4">4 · Hard</option><option value="5">5 · Very hard</option>
        </select></label>
      </fieldset>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="question-review-actions">
        <button className="secondary" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Verify record'}</button>
        <button className="secondary" type="button" disabled={saving} onClick={() => void save('rejected')}>Reject extraction</button>
      </div>
    </form>
  </details>
}
