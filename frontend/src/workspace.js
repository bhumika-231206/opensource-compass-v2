import { useCallback, useEffect, useRef, useState } from 'react'

export async function workspaceRequest(path, { method = 'GET', body, signal } = {}) {
  const headers = {}
  if (method !== 'GET') {
    const tokenResponse = await fetch('/api/auth/csrf', { cache: 'no-store', credentials: 'same-origin', redirect: 'error', signal })
    if (tokenResponse.status === 401) throw new Error('session-expired')
    if (!tokenResponse.ok) throw new Error('Could not verify this request.')
    headers['X-CSRF-Token'] = (await tokenResponse.json()).token
    if (body !== undefined) headers['Content-Type'] = 'application/json'
  }
  const response = await fetch('/api/workspace' + path, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store', credentials: 'same-origin', redirect: 'error', signal,
  })
  if (response.status === 401) throw new Error('session-expired')
  if (!response.ok) {
    const result = await response.json().catch(() => ({}))
    throw new Error(response.status === 409 ? 'This issue is already in your workspace.' : typeof result.detail === 'string' ? result.detail : 'Workspace request failed. Please try again.')
  }
  return response.status === 204 ? null : response.json()
}

const empty = { bookmarks: [], contributions: [], history: [], dashboard: null, preferences: null }

export function useWorkspace(user, onSessionExpired) {
  const [data, setData] = useState(empty)
  const [dataOwner, setDataOwner] = useState(null)
  const [loading, setLoading] = useState(false)
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [feedbackOwner, setFeedbackOwner] = useState(null)
  const generation = useRef(0)
  const pendingRef = useRef(false)

  const reload = useCallback(async (signal, owner) => {
    const current = generation.current
    const paths = ['/bookmarks', '/contributions', '/contributions/history', '/dashboard', '/preferences']
    const [bookmarks, contributions, history, dashboard, preferences] = await Promise.all(paths.map(path => workspaceRequest(path, { signal })))
    if (current === generation.current) { setData({ bookmarks: bookmarks.bookmarks, contributions: contributions.contributions,
      history: history.history, dashboard, preferences: preferences.preferences }); setDataOwner(owner) }
  }, [])

  useEffect(() => {
    generation.current += 1
    if (!user) return
    const controller = new AbortController()
    const start = window.setTimeout(() => { setData(empty); setLoading(true); setError(''); setMessage(''); setFeedbackOwner(user.username) }, 0)
    reload(controller.signal, user.username).catch(cause => {
      if (cause.name === 'AbortError') return
      if (cause.message === 'session-expired') onSessionExpired()
      else setError('Could not load your workspace. Refresh to try again.')
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => { window.clearTimeout(start); controller.abort(); generation.current += 1 }
  }, [user, reload, onSessionExpired])

  async function mutate(path, options, success) {
    if (pendingRef.current || !user) return false
    pendingRef.current = true; setPending(true); setError(''); setMessage(''); setFeedbackOwner(user.username)
    const current = generation.current
    try {
      await workspaceRequest(path, options)
      if (current === generation.current) {
        await reload(undefined, user.username)
        setMessage(success)
      }
      return true
    } catch (cause) {
      if (cause.message === 'session-expired') onSessionExpired()
      else if (current === generation.current) setError(cause.message)
      return false
    } finally { pendingRef.current = false; setPending(false) }
  }

  return { ...(user && dataOwner === user.username ? data : empty), loading: Boolean(user) && loading,
    pending: Boolean(user) && pending, message: user && feedbackOwner === user.username ? message : '',
    error: user && feedbackOwner === user.username ? error : '', mutate, reload }
}

export function issueInput(issue) {
  return { github_issue_id: issue.id ?? issue.github_issue_id, repository: issue.repository,
    issue_number: issue.number ?? issue.issue_number, title: issue.title, url: issue.url }
}
