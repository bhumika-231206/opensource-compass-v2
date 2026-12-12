const messages = new Map([
  ['unavailable', 'GitHub sign-in is not configured yet.'],
  ['denied', 'GitHub authorization was canceled.'],
  ['invalid', 'This sign-in attempt expired or is invalid. Please try again.'],
  ['failed', 'GitHub sign-in could not be completed. Please try again.'],
])

export function signInMessage() {
  const code = new URLSearchParams(window.location.search).get('auth_error')
  return code ? messages.get(code) || 'Sign-in could not be completed.' : ''
}

async function request(path, options) {
  const response = await fetch('/api/auth/' + path, {
    cache: 'no-store', credentials: 'same-origin', redirect: 'error', ...options,
  })
  if (response.status === 401) return null
  if (!response.ok) throw new Error('Authentication request failed')
  return response.status === 204 ? true : response.json()
}

export function identity(signal) {
  return request('me', { signal })
}

export async function signOut() {
  // Obtain a fresh session-bound token for this operation. Nothing is cached.
  const csrf = await request('csrf')
  if (csrf) await request('logout', { method: 'POST', headers: { 'X-CSRF-Token': csrf.token } })
}
