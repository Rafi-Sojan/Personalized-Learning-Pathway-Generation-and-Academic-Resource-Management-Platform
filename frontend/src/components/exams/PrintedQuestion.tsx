import { useEffect, useState } from 'react'
import { getExamQuestionPreview } from '../../services/exams'

/** Load private source pixels only when requested and release them when closed or unmounted. */
export function PrintedQuestion({ id, cropped }: { id: string; cropped: boolean }) {
  const [open, setOpen] = useState(false)
  const [url, setUrl] = useState('')
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    if (!open) return
    let disposed = false
    let source = ''
    getExamQuestionPreview(id).then(blob => {
      if (disposed) return
      source = URL.createObjectURL(blob)
      setUrl(source)
    }).catch(() => {
      if (!disposed) setFailed(true)
    })
    return () => {
      disposed = true
      if (source) URL.revokeObjectURL(source)
    }
  }, [open, id])

  const label = cropped ? 'printed question' : 'printed page'
  return <>
    <button type="button" className="secondary" aria-expanded={open} onClick={() => {
      setUrl('')
      setFailed(false)
      setOpen(!open)
    }}>{open ? 'Hide' : 'Show'} {label}</button>
    {open && <div aria-live="polite">
      {failed ? 'Preview unavailable. Open the original PDF to check the question.' :
        url ? <img alt={cropped ? 'Question as printed in the paper' : 'Original exam page'} src={url}
          style={{ display: 'block', maxWidth: '100%', height: 'auto' }} /> : 'Loading preview…'}
    </div>}
  </>
}
