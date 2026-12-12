import { useEffect, useState } from 'react'
import { identity, signInMessage, signOut } from './auth'

export default function AuthControls({ user, onUserChange, onSignOut }) {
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
      onSignOut()
    } catch {
      setMessage('Could not confirm sign-out. Please refresh and try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-controls" aria-live="polite">
      {busy ? <span className="auth-loading">{user ? 'Signing out…' : 'Checking sign-in…'}</span> : user ? (
        <div className="account-controls">
          {user.avatar_url ? <img className="avatar" src={user.avatar_url} referrerPolicy="no-referrer" alt="" /> : <span className="avatar avatar-fallback" aria-hidden="true">{user.username?.slice(0, 1).toUpperCase()}</span>}
          <span className="account-name">{user.username}</span>
          <button className="text-button" onClick={logout}>Sign out</button>
        </div>
      ) : <a className="button button-primary sign-in" href="/api/auth/github/login">Sign in with GitHub</a>}
      {message && <p className="auth-message" role="alert">{message}</p>}
    </div>
  )
}
