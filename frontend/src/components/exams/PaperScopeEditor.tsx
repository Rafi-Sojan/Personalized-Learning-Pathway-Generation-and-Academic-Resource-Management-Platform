import { useEffect, useState, type FormEvent } from 'react'
import { getExamPapers, removePaperScope, savePaperScope, type HistoricalPaper, type PaperScope } from '../../services/exams'
import type { RvceCatalog } from '../../services/rvce'

type Props = {
  courseId: string
  catalog: RvceCatalog | null
  paperVersion: number
  onOpenPaper: (resourceId: string, page: number | null) => Promise<void>
  onSaved: () => void
}

/** Keep scope evidence on the retained PDF, separate from course enrollment and grading. */
export function PaperScopeEditor({ courseId, catalog, paperVersion, onOpenPaper, onSaved }: Props) {
  const [open, setOpen] = useState(false)
  const [paperId, setPaperId] = useState('')
  const [papers, setPapers] = useState<HistoricalPaper[]>([])
  const [branch, setBranch] = useState('')
  const [semester, setSemester] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')
  const paper = papers.find((item) => item.id === paperId)
  const program = catalog?.program_schemes.find((item) => item.code === branch)
  const schemes = semester && program ? (Number(semester) <= 2 ? catalog?.common_first_year_schemes : program.schemes) : []

  /** Refresh the independent paper list on open, import or metadata change. */
  useEffect(() => {
    if (!open) return
    let active = true
    setLoading(true)
    setError('')
    getExamPapers(courseId).then((rows) => {
      if (active) setPapers(rows)
    }).catch(() => {
      if (active) { setPapers([]); setError('Unable to load source papers. Reopen to retry.') }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [open, courseId, paperVersion])

  /** Save or remove just the named cohort and refresh both archive and frequency results. */
  async function update(scope: PaperScope, remove = false) {
    setBusy(true)
    setError('')
    setStatus('')
    try {
      if (remove) await removePaperScope(paperId, scope)
      else await savePaperScope(paperId, scope)
      setStatus(remove ? 'Paper scope removed.' : 'Paper scope saved.')
      onSaved()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update paper scope.')
    } finally { setBusy(false) }
  }

  /** Require explicit metadata and a page reference for every new attribution. */
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    void update({ program_code: branch, semester: Number(semester), scheme_year: Number(data.get('scheme')), source_page: Number(data.get('page')) })
  }

  return <details className="question-review" onToggle={(event) => setOpen(event.currentTarget.open)}>
    <summary>Set paper branch, scheme and semester</summary>
    <p>Use the printed details only when they apply to the entire PDF. Add one entry per branch for a shared paper. Leave mixed or uncertain papers unassigned.</p>
    {error && <p role="alert">{error}</p>}
    {status && <p role="status">{status}</p>}
    {loading && <p role="status">Loading papers…</p>}
    {!loading && !error && !papers.length && <p>No retained PDFs for this subject.</p>}
    {papers.length > 0 && <form onSubmit={submit}>
      <fieldset className="form-grid" disabled={busy || loading}>
        <legend>Paper details</legend>
        <label>Retained PDF<select required value={paperId} onChange={(event) => {
          setPaperId(event.target.value)
          setBranch('')
          setSemester('')
          setError('')
          setStatus('')
        }}>
          <option value="">Choose a paper</option>
          {papers.map((item) => <option key={item.id} value={item.id}>{item.title} · {item.source} · {item.exam_year ?? 'Undated'}</option>)}
        </select></label>
        {paper && <>
          <button type="button" className="secondary" onClick={() => void onOpenPaper(paper.id, 1)}>Inspect PDF</button>
          {paper.scopes?.map((scope) => {
            const label = `${scope.program_code} · ${scope.scheme_year} scheme · Semester ${scope.semester}`
            return <div className="full-field" key={label}>
              <button type="button" className="secondary" onClick={() => void onOpenPaper(paper.id, scope.source_page)}>{label} · p. {scope.source_page}</button>
              <button type="button" className="secondary" aria-label={`Remove ${label}`} onClick={() => void update(scope, true)}>Remove</button>
            </div>
          })}
          <label>Printed branch<select required value={branch} onChange={(event) => setBranch(event.target.value)}>
            <option value="">Select branch</option>
            {catalog?.program_schemes.map((item) => <option key={item.code} value={item.code}>{item.code} · {item.name}</option>)}
          </select></label>
          <label>Printed semester<select required value={semester} onChange={(event) => setSemester(event.target.value)}>
            <option value="">Select semester</option>
            {[1,2,3,4,5,6,7,8].map((n) => <option key={n}>{n}</option>)}
          </select></label>
          <label>Printed scheme<select key={paper.id + branch + semester} required name="scheme">
            <option value="">Select scheme</option>
            {schemes?.map((year) => <option key={year}>{year}</option>)}
          </select></label>
          <label>Evidence page<input key={paper.id} type="number" name="page" required min={1} step={1} /></label>
          <button className="primary" disabled={!catalog}>Save paper scope</button>
        </>}
      </fieldset>
    </form>}
  </details>
}
