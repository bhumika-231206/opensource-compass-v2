import { useEffect, useRef, useState } from 'react'
import { workspaceRequest } from './workspace'

export default function IssueAssistant({ issue, user }) {
  const [state, setState] = useState({ loading: false, data: null, error: '' })
  const controller = useRef(null)
  useEffect(() => () => controller.current?.abort(), [])
  async function analyze() {
    controller.current?.abort()
    const request = new AbortController()
    controller.current = request
    setState({ loading: true, data: null, error: '' })
    const [owner, repo] = issue.repository.split('/')
    try {
      const data = await workspaceRequest('/assistant/analyze', { method: 'POST', body: { owner, repo, number: issue.number }, signal: request.signal })
      if (!request.signal.aborted) setState({ loading: false, data, error: '' })
    } catch (error) {
      if (!request.signal.aborted) setState({ loading: false, data: null, error: error.message === 'session-expired' ? 'Your session expired. Sign in again.' : error.message })
    }
  }
  return <details className="score-details assistant-panel"><summary>Contribution assistant</summary><div className="score-explanation">
    {!user ? <p><a href="/api/auth/github/login">Sign in</a> to analyze this public issue.</p> : <>
      <p>Get a practical starting plan from public issue context. Review the original discussion before acting.</p>
      <button className="button button-secondary" onClick={analyze} disabled={state.loading}>{state.loading ? 'Analyzing…' : 'Analyze issue'}</button>
      <div aria-live="polite">{state.error && <p role="alert">{state.error}</p>}{state.data && <>
        <p className="status-pill">{state.data.mode === 'ai' ? 'AI-generated guidance' : 'Deterministic guidance'}{state.data.fallback ? ' · Provider fallback' : ''}</p>
        <h4>Issue summary</h4><p>{state.data.summary}</p><h4>Estimated complexity</h4><p>{state.data.complexity}</p>
        {state.data.sections.map(section => <section key={section.title}><h4>{section.title}</h4><ul>{section.items.map((item, index) => <li key={index}>{item}</li>)}</ul></section>)}
        <h4>Your checklist</h4><div className="assistant-checklist">{state.data.checklist.map(item => <label key={item}><input type="checkbox"/>{item}</label>)}</div>
        <h4>Sources</h4><ul>{state.data.sources.map((url, index) => <li key={url}><a href={url} target="_blank" rel="noopener noreferrer">{index === 0 ? 'Original GitHub issue' : 'Public repository'} ↗</a></li>)}</ul><p className="muted">{state.data.limitation}</p>
      </>}</div>
    </>}
  </div></details>
}
