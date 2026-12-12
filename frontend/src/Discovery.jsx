import { useEffect, useRef, useState } from 'react'
import { issueInput, workspaceRequest } from './workspace'
import IssueAssistant from './IssueAssistant'

const kinds = ['any', 'bugs', 'documentation', 'features', 'testing', 'accessibility', 'performance']
const languages = ['', 'Python', 'JavaScript', 'TypeScript', 'Java', 'Go', 'Rust', 'C++']
const initial = { q: '', language: '', contribution_type: 'any', beginner: false, unassigned: false,
  max_age_days: '', active_within_days: '', max_comments: '', text_language: 'english', sort: 'opportunity' }
const presets = [
  { label: 'Good first issues', values: { beginner: true, sort: 'beginner' } },
  { label: 'Documentation', values: { contribution_type: 'documentation' } },
  { label: 'Low discussion', values: { max_comments: '5', sort: 'least_discussion' } },
]

function date(value) { return value ? new Date(value).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : 'Unknown' }
function Score({ label, value, kind }) { return <span className={`score score-${kind}`}><span>{label}</span><strong>{value}<small>/100</small></strong></span> }
function Excerpt({ text }) {
  const [open, setOpen] = useState(false)
  if (!text) return null
  const long = text.length > 220
  return <div className="excerpt"><p className="excerpt-text">{open || !long ? text : `${text.slice(0, 220).trimEnd()}…`}</p>{long && <button className="text-button" type="button" onClick={() => setOpen(!open)} aria-expanded={open}>{open ? 'Show less' : 'Read more'}</button>}</div>
}
function IssueCard({ issue, user, workspace, onBookmarks, onContributions, onGuestPrompt }) {
  const bookmark = workspace.bookmarks.find(item => item.github_issue_id === issue.id)
  const contribution = workspace.contributions.find(item => item.github_issue_id === issue.id)
  async function save() {
    if (!user) { onGuestPrompt(); return }
    if (bookmark) await workspace.mutate(`/bookmarks/${bookmark.id}`, { method: 'DELETE' }, 'Bookmark removed.')
    else await workspace.mutate('/bookmarks', { method: 'POST', body: issueInput(issue) }, 'Issue bookmarked.')
  }
  async function track() {
    if (!user) { onGuestPrompt(); return }
    if (contribution) { onContributions(); return }
    if (await workspace.mutate('/contributions', { method: 'POST', body: { ...issueInput(issue), status: 'interested' } }, 'Contribution added.')) onContributions()
  }
  return <article className="result-card"><div className="card-top"><span className="repo-name">{issue.repository} <span>· #{issue.number}</span></span><span className="card-date">Updated {date(issue.updated_at)}</span></div>
    <h3><a href={issue.url} target="_blank" rel="noopener noreferrer">{issue.title}<span className="external" aria-hidden="true">↗</span></a></h3>
    <Excerpt text={issue.body_excerpt}/>
    {issue.compatibility && <div className="match-panel"><div className="score-row"><Score label="Compatibility" value={issue.compatibility.score} kind="opportunity"/><Score label="Personalized rank" value={issue.personalized_score} kind="beginner"/></div><p>Evidence coverage: {issue.compatibility.evidence_coverage}% · {issue.compatibility.interpretation}</p><ul>{issue.compatibility.signals.map(signal => <li key={signal.signal}><strong>{signal.signal}:</strong> {signal.evidence} ({signal.value === null ? 'unknown' : `${Math.round(signal.value)}/100`})</li>)}</ul></div>}
    {!!issue.labels?.length && <div className="label-row">{issue.labels.map(label => <span className="issue-label" key={label}>{label}</span>)}</div>}
    <div className="card-footer"><div className="score-row"><Score label="Opportunity" value={issue.scores.opportunity} kind="opportunity"/><Score label="Beginner fit" value={issue.scores.beginner} kind="beginner"/></div><span className="meta-text">{!issue.assignment_known ? 'Assignment unknown' : issue.assignees ? 'Assigned' : 'Unassigned'} · {issue.comments} comments</span></div>
    <div className="discovery-actions"><button className="button button-secondary" disabled={workspace.pending || (user && workspace.loading)} onClick={save}>{bookmark ? '★ Saved · Remove' : '☆ Save issue'}</button><button className="button button-secondary" disabled={workspace.pending || (user && workspace.loading)} onClick={track}>{contribution ? 'View tracking' : 'Track contribution'}</button>{bookmark && <button className="text-button" onClick={onBookmarks}>Bookmarks →</button>}</div>
    <details className="score-details"><summary>How are these scores calculated?</summary><div className="score-explanation"><p>{issue.scores.explanations.join(' · ')}</p><p><strong>Opportunity:</strong> {Object.entries(issue.scores.opportunity_breakdown).map(([name, value]) => `${name} ${value}`).join(' · ')}</p><p><strong>Beginner:</strong> {Object.entries(issue.scores.beginner_breakdown).map(([name, value]) => `${name} ${value}`).join(' · ')}</p><small>Scores estimate visible signals and do not guarantee difficulty.</small></div></details>
    <IssueAssistant key={user?.id || "guest"} issue={issue} user={user}/>
  </article>
}
function RepoCard({ repo }) {
  return <article className="result-card"><div className="card-top"><span className="repo-name">PUBLIC REPOSITORY</span><span className="card-date">Updated {date(repo.updated_at)}</span></div><h3><a href={repo.url} target="_blank" rel="noopener noreferrer">{repo.full_name}<span className="external" aria-hidden="true">↗</span></a></h3><p className="repo-description">{repo.description || 'No description provided.'}</p><div className="repo-stats"><span>{repo.language || 'Language unspecified'}</span><span>★ {repo.stars} stars</span><span>{repo.open_issues} open issues</span>{repo.license && <span>{repo.license} license</span>}</div></article>
}
function Field({ label, children }) { return <label className="filter-field"><span>{label}</span>{children}</label> }

export default function Discovery({ user, workspace, onBookmarks, onContributions, onPreferences }) {
  const [personalized, setPersonalized] = useState(false)
  const [tab, setTab] = useState('issues')
  const [draft, setDraft] = useState(initial)
  const [filters, setFilters] = useState(initial)
  const [page, setPage] = useState(1)
  const [advanced, setAdvanced] = useState(false)
  const [retry, setRetry] = useState(0)
  const [guestPrompt, setGuestPrompt] = useState(false)
  const [state, setState] = useState({ status: 'loading', data: null, error: '' })
  const sequence = useRef(0)

  useEffect(() => {
    const controller = new AbortController()
    const current = ++sequence.current
    const query = new URLSearchParams({ page: String(page), per_page: '20' })
    for (const [key, value] of Object.entries(filters)) if (value !== '' && value !== false && (tab === 'issues' || ['q', 'language', 'sort'].includes(key))) query.set(key, String(value))
    if (tab === 'repositories' && !['best_match', 'stars', 'recently_updated'].includes(filters.sort)) query.set('sort', 'best_match')
    setState(previous => ({ ...previous, status: 'loading', error: '' }))
    fetch(`/api/discovery/${tab}?${query}`, { signal: controller.signal })
      .then(async response => {
        const result = await response.json()
        if (!response.ok) { const error = new Error(typeof result.detail === 'string' ? result.detail : 'Search failed. Please check your filters.'); error.rateLimited = response.status === 429; error.retryAfter = response.headers.get('Retry-After'); throw error }
        return result
      })
      .then(data => { if (current === sequence.current) setState({ status: 'ready', data, error: '' }) })
      .catch(error => { if (error.name !== 'AbortError' && current === sequence.current) setState({ status: error.rateLimited ? 'rate-limit' : 'error', data: null, error: error.rateLimited ? `GitHub rate limit reached. Try again in about ${error.retryAfter || 60} seconds.` : error.message }) })
    return () => controller.abort()
  }, [tab, filters, page, retry])

  function update(name, value) { setDraft(current => ({ ...current, [name]: value })) }
  function submit(event) { event.preventDefault(); setPage(1); setFilters({ ...draft }) }
  function selectTab(next) { if (next === tab) return; setState({ status: 'loading', data: null, error: '' }); setTab(next); setPage(1); const sort = next === 'repositories' ? 'best_match' : 'opportunity'; setFilters(current => ({ ...current, sort })); setDraft(current => ({ ...current, sort })) }
  function applyPreset(values) { const next = { ...initial, ...values }; if (tab !== 'issues') setState({ status: 'loading', data: null, error: '' }); setTab('issues'); setDraft(next); setFilters(next); setPage(1) }
  const active = Object.entries(filters).filter(([key, value]) => !['q', 'sort'].includes(key) && value !== initial[key]).map(([key, value]) => ({ key, label: key.replaceAll('_', ' '), value: value === true ? 'on' : String(value) }))
  const pagination = state.data?.pagination
  const from = state.data?.items.length ? (page - 1) * 20 + 1 : 0
  const to = from ? from + state.data.items.length - 1 : 0

  return <section className="page-section discovery" aria-label="Discover public contribution opportunities">
    <div className="page-heading"><span className="eyebrow">DISCOVER / OPEN SOURCE</span><h1>Find work worth doing.</h1><p>Explore public GitHub issues and repositories, with clear signals to help you choose where to contribute.</p></div>
    <div className="tab-list" role="tablist" aria-label="Recommendation view"><button className={!personalized ? 'tab active' : 'tab'} role="tab" aria-selected={!personalized} onClick={() => setPersonalized(false)}>All discovery</button><button className={personalized ? 'tab active' : 'tab'} role="tab" aria-selected={personalized} onClick={() => setPersonalized(true)}>For You</button></div>
    {personalized && <ForYou key={user?.id || 'guest'} user={user} workspace={workspace} onBookmarks={onBookmarks} onContributions={onContributions} onPreferences={onPreferences}/>}
    <div hidden={personalized}>
    <div className="search-panel"><div className="tab-list" role="tablist" aria-label="Discovery type">{['issues', 'repositories'].map(name => <button key={name} type="button" role="tab" aria-selected={tab === name} onClick={() => selectTab(name)} className={tab === name ? 'tab active' : 'tab'}>{name === 'issues' ? 'Issues' : 'Repositories'}</button>)}</div>
      <form onSubmit={submit}><label className="search-label" htmlFor="discovery-query">Search keywords or owner/repository</label><div className="search-row"><span className="search-icon" aria-hidden="true">⌕</span><input id="discovery-query" maxLength="120" value={draft.q} onChange={event => update('q', event.target.value)} placeholder="Search topics, issues, or owner/repository"/><button className="button button-primary" type="submit">Search <span aria-hidden="true">→</span></button></div>
        <div className="preset-row"><span>Try:</span>{presets.map(preset => <button type="button" className="preset" key={preset.label} onClick={() => applyPreset(preset.values)}>{preset.label}</button>)}</div>
        <div className="filters-heading"><span className="eyebrow">REFINE RESULTS</span><button type="button" className="text-button" onClick={() => setAdvanced(!advanced)} aria-expanded={advanced}>{advanced ? 'Hide' : 'More'} filters <span aria-hidden="true">{advanced ? '−' : '+'}</span></button></div>
        <div className="filter-grid"><Field label="Language"><select value={draft.language} onChange={event => update('language', event.target.value)}>{languages.map(value => <option key={value} value={value}>{value || 'Any language'}</option>)}</select></Field>
          {tab === 'issues' && <Field label="Contribution type"><select value={draft.contribution_type} onChange={event => update('contribution_type', event.target.value)}>{kinds.map(value => <option key={value} value={value}>{value === 'any' ? 'Any type' : value}</option>)}</select></Field>}
          <Field label="Sort by"><select value={draft.sort} onChange={event => update('sort', event.target.value)}>{(tab === 'issues' ? [['opportunity', 'Opportunity score'], ['beginner', 'Beginner suitability'], ['newest', 'Newest'], ['recently_updated', 'Recently updated'], ['least_discussion', 'Least discussion']] : [['best_match', 'Best match'], ['stars', 'Stars'], ['recently_updated', 'Recently updated']]).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></Field></div>
        {advanced && tab === 'issues' && <div className="filter-grid advanced-filters"><Field label="Issue text language"><select value={draft.text_language} onChange={event => update('text_language', event.target.value)}><option value="english">English first</option><option value="all">All languages</option></select></Field><Field label="Created within"><select value={draft.max_age_days} onChange={event => update('max_age_days', event.target.value)}><option value="">Any age</option><option value="30">30 days</option><option value="90">90 days</option><option value="365">1 year</option></select></Field><Field label="Active within"><select value={draft.active_within_days} onChange={event => update('active_within_days', event.target.value)}><option value="">Any time</option><option value="30">30 days</option><option value="90">90 days</option><option value="365">1 year</option></select></Field><Field label="Maximum comments"><select value={draft.max_comments} onChange={event => update('max_comments', event.target.value)}><option value="">Any</option><option value="0">0</option><option value="5">5</option><option value="20">20</option></select></Field><label className="check-field"><input type="checkbox" checked={draft.beginner} onChange={event => update('beginner', event.target.checked)}/>Beginner labels</label><label className="check-field"><input type="checkbox" checked={draft.unassigned} onChange={event => update('unassigned', event.target.checked)}/>Unassigned</label></div>}
      </form></div>
    {active.length > 0 && <div className="active-filters"><span>Active filters</span>{active.map(item => <span className="active-chip" key={item.key}>{item.label}: {item.value}</span>)}<button className="text-button" onClick={() => { setDraft(initial); setFilters(initial); setPage(1) }}>Clear all</button></div>}
    <div className="results-heading"><div><span className="eyebrow">SEARCH RESULTS</span><h2>{tab === 'issues' ? 'Issues' : 'Repositories'} <span className="result-count">{pagination?.candidate_count ?? '—'}</span></h2></div>{pagination && <p>Showing {from}–{to} of {pagination.candidate_count} ranked candidates</p>}</div>
    {guestPrompt && !user && <div className="guest-prompt" role="status">Sign in with GitHub to save issues and track contributions. <a href="/api/auth/github/login">Sign in</a><button className="text-button" onClick={() => setGuestPrompt(false)}>Dismiss</button></div>}
    <div aria-live="polite" className="results-region">
      {state.status === 'loading' && <div className="skeleton-list" aria-label="Searching public GitHub results">{[1, 2, 3].map(n => <div className="skeleton-card" key={n}><i/><i/><i/><i/></div>)}</div>}
      {(state.status === 'error' || state.status === 'rate-limit') && <div className="feedback-panel" role="alert"><h3>{state.status === 'rate-limit' ? 'GitHub needs a moment' : 'Could not load results'}</h3><p>{state.error}</p><button className="button button-secondary" onClick={() => setRetry(value => value + 1)}>Try again</button></div>}
      {state.status === 'ready' && <>{!state.data.items.length ? <div className="feedback-panel"><h3>No matches in this candidate pool</h3><p>Try broader filters or a different search. GitHub results are limited to the first 100 candidates.</p><button className="button button-secondary" onClick={() => { setDraft(initial); setFilters(initial); setPage(1) }}>Clear filters</button></div> : <div className="results-list">{state.data.items.map(item => tab === 'issues' ? <IssueCard key={item.url} issue={item} user={user} workspace={workspace} onBookmarks={onBookmarks} onContributions={onContributions} onGuestPrompt={() => setGuestPrompt(true)}/> : <RepoCard key={item.url} repo={item}/>)}</div>}
        <div className="pagination"><button type="button" disabled={page === 1} onClick={() => setPage(value => value - 1)}>← Previous</button><span>Page {page} · {pagination.candidate_count} candidates</span><button type="button" disabled={!pagination.has_next} onClick={() => setPage(value => value + 1)}>Next →</button></div><p className="limitations">{state.data.limitations.join(' ')}</p></>}
    </div>
    </div>
  </section>
}

function ForYou({ user, workspace, onBookmarks, onContributions, onPreferences }) {
  const [state, setState] = useState({ loading: true, data: null, error: '' })
  const [retry, setRetry] = useState(0)
  const preferencesKey = JSON.stringify(workspace.preferences)
  useEffect(() => {
    if (!user) return
    const controller = new AbortController()
    setState({ loading: true, data: null, error: '' })
    workspaceRequest('/recommendations', { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setState({ loading: false, data, error: '' })
    }).catch(error => {
      if (!controller.signal.aborted) setState({ loading: false, data: null, error: error.message === 'session-expired' ? 'Sign in again to see your recommendations.' : error.message })
    })
    return () => controller.abort()
  }, [user, preferencesKey, retry])
  if (!user) return <div className="feedback-panel"><h2>Your next contribution</h2><p><a href="/api/auth/github/login">Sign in with GitHub</a> and set preferences for personalized recommendations.</p></div>
  return <div className="personalized-results"><div className="results-heading"><h2>For You</h2><button className="button button-secondary" onClick={onPreferences}>Edit preferences</button></div>
    {state.loading && <p role="status">Finding matching opportunities…</p>}
    {state.error && <div className="feedback-panel" role="alert"><p>{state.error}</p><button className="button button-secondary" onClick={() => setRetry(value => value + 1)}>Try again</button></div>}
    {state.data && <>{state.data.needs_preferences ? <div className="feedback-panel"><h3>Tell us what interests you</h3><p>Set your languages, skills or contribution preferences to get started.</p><button className="button button-primary" onClick={onPreferences}>Set preferences</button></div> : !state.data.items.length ? <div className="feedback-panel"><h3>No matching opportunities in this pool</h3><p>Try updating your preferences or explore All discovery.</p></div> : <div className="results-list">{state.data.items.map(issue => <IssueCard key={issue.url} issue={issue} user={user} workspace={workspace} onBookmarks={onBookmarks} onContributions={onContributions}/>)}</div>}<p className="limitations">{state.data.limitations.join(' ')}</p></>}
  </div>
}
