export async function notesRequest(path = '', { method = 'GET', body, signal } = {}) {
  const headers = {}
  if (method !== 'GET') {
    const tokenResponse = await fetch('/api/auth/csrf', {
      cache: 'no-store', credentials: 'same-origin', redirect: 'error', signal,
    })
    if (tokenResponse.status === 401) throw new Error('session-expired')
    if (!tokenResponse.ok) throw new Error('Could not verify this request.')
    headers['X-CSRF-Token'] = (await tokenResponse.json()).token
    if (body !== undefined) headers['Content-Type'] = 'application/json'
  }
  const response = await fetch('/api/notes' + path, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store', credentials: 'same-origin', redirect: 'error', signal,
  })
  if (response.status === 401) throw new Error('session-expired')
  if (!response.ok) throw new Error('The note request failed. Please try again.')
  return response.status === 204 ? null : response.json()
}
