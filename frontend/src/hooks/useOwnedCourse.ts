import { useEffect } from 'react'
import { useSearchParams } from 'react-router-dom'
import { getCourses } from '../services/courses'
import { useAsync } from './useAsync'

/** Resolve the URL against the owned subjects without refetching them on each selection. */
export function useOwnedCourse() {
  const [params, setParams] = useSearchParams()
  const { data: courses, loading, error: courseError } = useAsync(getCourses, [])
  const requested = params.get('course_id')
  const courseId = courses.find((course) => course.id === requested)?.id ?? courses[0]?.id ?? ''

  useEffect(() => {
    if (courseId && courseId !== requested) setParams({ course_id: courseId }, { replace: true })
  }, [courseId, requested, setParams])

  /** Replace the subject in the current workspace URL. */
  function selectCourse(id: string) {
    setParams({ course_id: id }, { replace: true })
  }

  return { courses, courseId, selectCourse, loading, courseError }
}
