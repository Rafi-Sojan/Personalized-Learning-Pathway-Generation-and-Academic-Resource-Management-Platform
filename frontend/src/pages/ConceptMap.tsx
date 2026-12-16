import { useCallback, useState } from 'react'
import { Link } from 'react-router-dom'
import { ConceptMapView } from '../components/concept-map/ConceptMapView'
import { useAsync } from '../hooks/useAsync'
import { getConcepts, reviewPrerequisite } from '../services/concepts'
import { useOwnedCourse } from '../hooks/useOwnedCourse'
import type { Concept } from '../types'

/** Present the graph's named relationships without requiring pan, zoom or node traversal. */
function TopicList({ concepts }: { concepts: Concept[] }) {
  const names = new Map(concepts.map((concept) => [concept.id, concept.name]))
  return <ol className="concept-outline" aria-label="Syllabus topics">
    {concepts.map((concept) => <li key={concept.id}>
      <strong>{concept.name}</strong>
      <p>{concept.unit_label ? `Unit ${concept.unit_label}` : 'Unit unavailable'} · {concept.source_page ? `PDF page ${concept.source_page}` : 'Page unavailable'} · {concept.review_status?.replace(/_/g, ' ') ?? 'Review status unavailable'}</p>
      {concept.parent_concept_id && <p>Subtopic of {names.get(concept.parent_concept_id) ?? 'an unavailable topic'}</p>}
      {concept.prerequisites.length > 0 && <p>Prerequisites: {concept.prerequisites.map((id) => names.get(id) ?? 'Unknown topic').join(', ')}</p>}
    </li>)}
  </ol>
}

/** Display syllabus-derived concepts and their source locations for the selected course. */
export function ConceptMap() {
  const { courses, courseId, selectCourse, courseError, loading } = useOwnedCourse()
  const [listView, setListView] = useState(false)
  const selectedCourse = courses.find((course) => course.id === courseId)
  return <main>
    <div className="eyebrow">Built from your syllabus copy</div>
    <h1>Concept map</h1>
    <p className="lede">Review mapped topics by syllabus unit and verify each topic against its source page.</p>
    <section className="panel">
      <div className="panel-heading"><div><span className="section-kicker">Course concept graph</span><h2>{selectedCourse?.title ?? 'Select a course'}</h2></div>
        <label className="inline-select">Subject<select disabled={!courses.length} value={courseId} onChange={(event) => selectCourse(event.target.value)}>{courses.map((course) => <option key={course.id} value={course.id}>{course.code} · {course.title}</option>)}</select></label>
      </div>
      {courseError && <p className="form-error" role="alert">{courseError}</p>}
      {loading ? <p role="status">Loading subjects…</p> : !courseError && <CourseConceptMap key={courseId} courseId={courseId} listView={listView} onViewChange={setListView} />}
    </section>
  </main>
}

/** Scope graph results and review feedback to the selected course. */
function CourseConceptMap({ courseId, listView, onViewChange }: { courseId: string, listView: boolean, onViewChange: (value: boolean) => void }) {
  const [reviewError, setReviewError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  /** Request only concepts belonging to the selected course. */
  const loadConcepts = useCallback(() => courseId ? getConcepts(courseId) : Promise.resolve([]), [courseId, refreshKey])
  const { data, loading, error } = useAsync(loadConcepts, [])

  /** Submit a reviewer decision and reload the graph after the API accepts it. */
  async function reviewEdge(conceptId: string, prerequisiteId: string, status: 'accepted' | 'rejected') {
    setReviewError('')
    try { await reviewPrerequisite(conceptId, prerequisiteId, status); setRefreshKey((key) => key + 1) }
    catch (reason) { setReviewError(reason instanceof Error ? reason.message : 'Unable to review prerequisite') }
  }

  return <>
      {(reviewError || error) && <p className="form-error" role="alert">{reviewError || error}</p>}
      {loading ? <p role="status">Loading concepts…</p> : data.length ? <>
        <div className="action-row" role="group" aria-label="Topic display">
          <button className={listView ? 'secondary' : 'primary'} type="button" aria-pressed={!listView} onClick={() => onViewChange(false)}>Graph view</button>
          <button className={listView ? 'primary' : 'secondary'} type="button" aria-pressed={listView} onClick={() => onViewChange(true)}>List view</button>
        </div>
        {listView ? <TopicList concepts={data} /> : <ConceptMapView concepts={data} />}
      </> : !error && <div className="empty-state"><p>No concepts are mapped for this course yet.</p><Link className="secondary" to={courseId ? `/syllabus?course_id=${encodeURIComponent(courseId)}` : '/syllabus'}>Add a syllabus copy and generate the map</Link></div>}
      {data.some((concept) => concept.suggested_prerequisites.length > 0) && <div className="exam-frequency-list"><h3>Suggested prerequisites · pending review</h3>{data.flatMap((concept) => concept.suggested_prerequisites.map((prerequisiteId) => {
        const prerequisite = data.find((item) => item.id === prerequisiteId)
        return <article className="roadmap-row" key={`${concept.id}-${prerequisiteId}`}><span className="roadmap-number">→</span><div><strong>{concept.name}</strong><p>Suggested prerequisite: {prerequisite?.name ?? 'Unknown topic'} · verify against syllabus before roadmap use</p><button className="secondary" type="button" onClick={() => void reviewEdge(concept.id, prerequisiteId, 'accepted')}>Accept</button> <button className="secondary" type="button" onClick={() => void reviewEdge(concept.id, prerequisiteId, 'rejected')}>Reject</button></div></article>
      }))}</div>}
  </>
}
