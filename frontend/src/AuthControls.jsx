import { useEffect, useState } from 'react'
import { identity, signInMessage, signOut } from './auth'

export default function AuthControls({ user, onUserChange }) {
  const [busy, setBusy] = useState(true)
  const [message, setMessage] = useState(signInMessage)

  useEffect(() => {
    const controller = new AbortController()
    if (new URLSearchParams(window.location.search).has('auth_error')) {
      window.history.replaceState(null, '', '/')
    }
    identity(controller.signal)
      .then(onUserChange)
      .catch(error => {
        if (error.name !== 'AbortError') setMessage('Could not check your sign-in. Please refresh.')
      })
      .finally(() => { if (!controller.signal.aborted) setBusy(false) })
    return () => controller.abort()
  }, [onUserChange])

  async function logout() {
    setBusy(true)
    setMessage('')
    try {
      await signOut()
      onUserChange(null)
    } catch {
      setMessage('Could not confirm sign-out. Please refresh and try again.')
    } finally {
      setBusy(false)
    }
  }

  const action = 'inline-flex items-center rounded-lg bg-slate-900 px-4 py-2 font-semibold text-white hover:bg-slate-700'
  return (
    <div className="mt-8" aria-live="polite">
      {busy ? <p>{user ? 'Signing out…' : 'Checking sign-in…'}</p> : user ? (
        <div className="flex flex-wrap items-center gap-3">
          {user.avatar_url && <img className="h-9 w-9 rounded-full" src={user.avatar_url} referrerPolicy="no-referrer" alt="" />}
          <span>{user.username}</span>
          <button className={action} onClick={logout}>Sign out</button>
        </div>
      ) : <a className={action} href="/api/auth/github/login">Sign in with GitHub</a>}
      {message && <p className="mt-2 text-red-700" role="alert">{message}</p>}
    </div>
  )
}
