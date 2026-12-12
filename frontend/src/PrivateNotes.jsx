import { useEffect, useState } from 'react'
import { identity } from './auth'
import { notesRequest } from './notes'

export default function PrivateNotes({ onSessionExpired }) {
  const [notes, setNotes] = useState([])
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [editingId, setEditingId] = useState(null)
  const [loading, setLoading] = useState(true)
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    notesRequest('', { signal: controller.signal })
      .then(result => setNotes(result.notes))
      .catch(cause => {
        if (cause.name === 'AbortError') return
        if (cause.message === 'session-expired') onSessionExpired()
        else setError('Could not load notes. Please refresh to try again.')
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [onSessionExpired])

  useEffect(() => {
    let active = true
    async function checkSession() {
      try {
        if (!await identity() && active) onSessionExpired()
      } catch {
        // A transient connection failure does not prove the session ended.
      }
    }
    const timer = window.setInterval(checkSession, 60000)
    window.addEventListener('focus', checkSession)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener('focus', checkSession)
    }
  }, [onSessionExpired])

  function resetForm() {
    setEditingId(null)
    setTitle('')
    setContent('')
  }

  async function save(event) {
    event.preventDefault()
    if (pending) return
    setPending(true)
    setMessage('')
    setError('')
    try {
      const result = await notesRequest(editingId === null ? '' : `/${editingId}`, {
        method: editingId === null ? 'POST' : 'PATCH', body: { title, content },
      })
      setNotes(current => editingId === null
        ? [result.note, ...current]
        : current.map(note => note.id === editingId ? result.note : note))
      setMessage(editingId === null ? 'Note saved.' : 'Note updated.')
      resetForm()
    } catch (cause) {
      if (cause.message === 'session-expired') onSessionExpired()
      else setError(cause.message)
    } finally {
      setPending(false)
    }
  }

  async function remove(note) {
    if (pending || !window.confirm(`Delete “${note.title}”?`)) return
    setPending(true)
    setMessage('')
    setError('')
    try {
      await notesRequest(`/${note.id}`, { method: 'DELETE' })
      setNotes(current => current.filter(item => item.id !== note.id))
      if (editingId === note.id) resetForm()
      setMessage('Note deleted.')
    } catch (cause) {
      if (cause.message === 'session-expired') onSessionExpired()
      else setError(cause.message)
    } finally {
      setPending(false)
    }
  }

  return (
    <section className="mt-12 rounded-2xl border border-slate-200 p-6" aria-labelledby="notes-heading">
      <h2 id="notes-heading" className="text-2xl font-semibold">My private notes</h2>
      <form onSubmit={save} className="mt-5 space-y-4">
        <div>
          <label htmlFor="note-title" className="block font-medium">Title</label>
          <input id="note-title" required maxLength={120} value={title} onChange={event => setTitle(event.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 p-2" />
        </div>
        <div>
          <label htmlFor="note-content" className="block font-medium">Content</label>
          <textarea id="note-content" maxLength={10000} value={content} onChange={event => setContent(event.target.value)}
            className="mt-1 min-h-28 w-full rounded-lg border border-slate-300 p-2" />
        </div>
        <div className="flex gap-3">
          <button disabled={pending} className="rounded-lg bg-slate-900 px-4 py-2 font-semibold text-white disabled:opacity-50">
            {pending ? 'Saving…' : editingId === null ? 'Save note' : 'Save changes'}
          </button>
          {editingId !== null && <button type="button" disabled={pending} onClick={resetForm}>Cancel edit</button>}
        </div>
      </form>
      <div aria-live="polite" className="mt-4">
        {error && <p role="alert" className="text-red-700">{error}</p>}
        {message && <p className="text-emerald-700">{message}</p>}
        {loading && <p>Loading notes…</p>}
        {!loading && !error && notes.length === 0 && <p>No notes yet.</p>}
      </div>
      <ul className="mt-5 space-y-4">
        {notes.map(note => <li key={note.id} className="rounded-lg border border-slate-200 p-4">
          <h3 className="font-semibold">{note.title}</h3>
          <p className="mt-2 whitespace-pre-wrap break-words">{note.content}</p>
          <div className="mt-3 flex gap-4">
            <button type="button" disabled={pending} className="text-sky-700 disabled:opacity-50"
              onClick={() => { setEditingId(note.id); setTitle(note.title); setContent(note.content); setMessage(''); setError('') }}>Edit</button>
            <button type="button" disabled={pending} className="text-red-700 disabled:opacity-50" onClick={() => remove(note)}>Delete</button>
          </div>
        </li>)}
      </ul>
    </section>
  )
}
