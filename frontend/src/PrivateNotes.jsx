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
    <section className="page-section" aria-labelledby="notes-heading">
      <div className="page-heading"><span className="eyebrow">YOUR WORKSPACE</span><h1 id="notes-heading">My Notes</h1><p>Keep useful context close while you explore contribution opportunities. Only you can see these notes.</p></div>
      <div className="notes-panel"><h2>{editingId === null ? 'Create a note' : 'Edit note'}</h2>
      <form onSubmit={save} className="note-form">
        <div>
          <label htmlFor="note-title">Title</label>
          <input id="note-title" required maxLength={120} value={title} onChange={event => setTitle(event.target.value)}
            className="note-input" />
        </div>
        <div>
          <label htmlFor="note-content">Content</label>
          <textarea id="note-content" maxLength={10000} value={content} onChange={event => setContent(event.target.value)}
            className="note-input" />
        </div>
        <div className="note-actions">
          <button disabled={pending} className="button button-primary">
            {pending ? 'Saving…' : editingId === null ? 'Save note' : 'Save changes'}
          </button>
          {editingId !== null && <button className="text-button" type="button" disabled={pending} onClick={resetForm}>Cancel edit</button>}
        </div>
      </form>
      <div aria-live="polite" className="notes-feedback">
        {error && <p role="alert">{error}</p>}
        {message && <p className="success">{message}</p>}
        {loading && <p>Loading notes…</p>}
        {!loading && !error && notes.length === 0 && <p>No notes yet. Save your first note above.</p>}
      </div>
      <ul className="notes-list">
        {notes.map(note => <li key={note.id} className="note-card">
          <h3>{note.title}</h3>
          <p>{note.content}</p>
          <div className="note-card-actions">
            <button type="button" disabled={pending} className="text-button"
              onClick={() => { setEditingId(note.id); setTitle(note.title); setContent(note.content); setMessage(''); setError('') }}>Edit</button>
            <button type="button" disabled={pending} className="text-button delete" onClick={() => remove(note)}>Delete</button>
          </div>
        </li>)}
      </ul>
      </div>
    </section>
  )
}
