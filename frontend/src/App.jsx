import { createElement, useCallback, useEffect, useState } from 'react'
import AuthControls from "./AuthControls"
import PrivateNotes from './PrivateNotes'
import Discovery from './Discovery'

export default function App() {
  const [info, setInfo] = useState(null)
  const [status, setStatus] = useState('loading')
  const [error, setError] = useState('')
  const [databaseStatus, setDatabaseStatus] = useState('loading')
  const [user, setUser] = useState(null)
  const expireSession = useCallback(() => setUser(null), [])

  useEffect(() => {
    const controller = new AbortController()
    async function load() {
      try {
        const [infoResponse, healthResponse] = await Promise.all([
          fetch('/api/info', { signal: controller.signal }),
          fetch('/api/health', { signal: controller.signal }),
        ])
        if (!infoResponse.ok || !healthResponse.ok) throw new Error('The backend did not respond successfully.')
        const [project, health] = await Promise.all([infoResponse.json(), healthResponse.json()])
        if (health.status !== 'ok') throw new Error('The backend reported an unhealthy status.')
        setInfo(project)
        setStatus('connected')
      } catch (cause) {
        if (cause.name !== 'AbortError') {
          setError(cause.message || 'Could not connect to the backend.')
          setStatus('error')
        }
      }
    }
    async function checkDatabase() {
      try {
        const response = await fetch('/api/ready', { signal: controller.signal })
        if (!response.ok) throw new Error('unavailable')
        const result = await response.json()
        setDatabaseStatus(result.status === 'ready' ? 'connected' : 'unavailable')
      } catch (cause) {
        if (cause.name !== 'AbortError') setDatabaseStatus('unavailable')
      }
    }
    load()
    checkDatabase()
    return () => controller.abort()
  }, [])

  return (
    <main className="min-h-screen bg-white text-slate-900">
      <div className="mx-auto max-w-4xl px-6 py-16 sm:py-24">
        <div className="mb-12 inline-flex h-12 w-12 items-center justify-center rounded-xl bg-sky-500 text-xl font-bold text-white" aria-hidden="true">✦</div>
        <p className="mb-3 text-sm font-semibold uppercase tracking-widest text-sky-600">Open source starts here</p>
        <h1 className="max-w-2xl text-5xl font-bold tracking-tight sm:text-6xl">{info?.name || 'OpenSource Compass'}</h1>
        <p className="mt-6 max-w-xl text-xl leading-relaxed text-slate-600">{info?.tagline || 'Discover smarter. Contribute confidently.'}</p>
        {createElement(AuthControls, { user, onUserChange: setUser })}
        {user && createElement(PrivateNotes, { key: user.username, onSessionExpired: expireSession })}
        {createElement(Discovery)}
        <section className="mt-16 rounded-2xl border border-sky-100 bg-sky-50 p-6" aria-live="polite">
          <h2 className="text-lg font-semibold">Application status</h2>
          {status === 'loading' && <p className="mt-2 text-slate-600">Checking backend connection…</p>}
          {status === 'connected' && <p className="mt-2 text-emerald-700">● Backend connected · Version {info.version}</p>}
          {status === 'error' && <p className="mt-2 text-red-700">● Backend unavailable: {error} Please refresh to try again.</p>}
          {databaseStatus === 'loading' && <p className="mt-2 text-slate-600">Checking database connection…</p>}
          {databaseStatus === 'connected' && <p className="mt-2 text-emerald-700">● Database connected</p>}
          {databaseStatus === 'unavailable' && <p className="mt-2 text-red-700">● Database unavailable. Please refresh to try again.</p>}
        </section>
      </div>
    </main>
  )
}
