import { createElement, useEffect, useRef, useState } from 'react'

const kinds = ['any', 'bugs', 'documentation', 'features', 'testing', 'accessibility', 'performance']
const languages = ['', 'Python', 'JavaScript', 'TypeScript', 'Java', 'Go', 'Rust', 'C++']

function Score({ label, value }) {
  return <span className="rounded-full bg-sky-100 px-3 py-1 text-sm font-semibold text-sky-900">{label}: {value}/100</span>
}

function IssueCard({ issue }) {
  return <article className="rounded-2xl border border-sky-100 bg-white p-5 shadow-sm">
    <p className="text-sm text-slate-500">{issue.repository} · #{issue.number}</p>
    <h3 className="mt-1 text-lg font-semibold"><a className="text-sky-800 underline decoration-sky-300 hover:text-sky-600" href={issue.url} target="_blank" rel="noopener noreferrer">{issue.title}</a></h3>
    {issue.body_excerpt && <p className="mt-2 line-clamp-3 whitespace-pre-wrap text-sm text-slate-700">{issue.body_excerpt}</p>}
    <div className="mt-3 flex flex-wrap gap-2">{createElement(Score, { label: 'Opportunity', value: issue.scores.opportunity })}{createElement(Score, { label: 'Beginner suitability', value: issue.scores.beginner })}</div>
    <p className="mt-3 text-xs text-slate-500">{issue.assignees ? 'Assigned' : 'Unassigned'} · {issue.comments} comments · Updated {issue.updated_at?.slice(0, 10)}</p>
    {!!issue.labels.length && <p className="mt-2 text-xs text-slate-600">Labels: {issue.labels.join(', ')}</p>}
    <details className="mt-3 rounded-lg bg-sky-50 p-3 text-sm"><summary className="cursor-pointer font-medium text-sky-900">Why these scores?</summary>
      <p className="mt-2 text-slate-700">{issue.scores.explanations.join(' · ')}</p>
      <p className="mt-2 text-slate-600">Opportunity: {Object.entries(issue.scores.opportunity_breakdown).map(([name, value]) => `${name} ${value}`).join(' · ')}</p>
      <p className="mt-1 text-slate-600">Beginner: {Object.entries(issue.scores.beginner_breakdown).map(([name, value]) => `${name} ${value}`).join(' · ')}</p>
      <p className="mt-2 text-slate-500">Scores are estimates from visible signals, not a guarantee of difficulty.</p>
    </details>
  </article>
}

function RepoCard({ repo }) {
  return <article className="rounded-2xl border border-sky-100 bg-white p-5 shadow-sm">
    <h3 className="text-lg font-semibold"><a className="text-sky-800 underline decoration-sky-300 hover:text-sky-600" href={repo.url} target="_blank" rel="noopener noreferrer">{repo.full_name}</a></h3>
    <p className="mt-2 text-sm text-slate-700">{repo.description || 'No description provided.'}</p>
    <p className="mt-3 text-xs text-slate-500">{repo.language || 'Language unspecified'} · {repo.stars} stars · {repo.open_issues} open issues · License: {repo.license || 'unverified'}</p>
  </article>
}

const initial = { q: '', language: '', contribution_type: 'any', beginner: false, unassigned: false,
  max_age_days: '', active_within_days: '', max_comments: '', text_language: 'english', sort: 'opportunity' }

export default function Discovery() {
  const [tab, setTab] = useState('issues')
  const [draft, setDraft] = useState(initial)
  const [filters, setFilters] = useState(initial)
  const [page, setPage] = useState(1)
  const [state, setState] = useState({ status: 'loading', data: null, error: '' })
  const sequence = useRef(0)

  useEffect(() => {
    const controller = new AbortController()
    const current = ++sequence.current
    const query = new URLSearchParams({ page: String(page), per_page: '20' })
    for (const [key, value] of Object.entries(filters)) {
      if (value !== '' && value !== false && (tab === 'issues' || ['q', 'language', 'sort'].includes(key))) query.set(key, String(value))
    }
    if (tab === 'repositories' && !['best_match', 'stars', 'recently_updated'].includes(filters.sort)) query.set('sort', 'best_match')
    setState(previous => ({ ...previous, status: 'loading', error: '' }))
    fetch(`/api/discovery/${tab}?${query}`, { signal: controller.signal })
      .then(async response => {
        const result = await response.json()
        if (!response.ok) {
          const error = new Error(result.detail || 'Search failed. Please try again.')
          error.rateLimited = response.status === 429
          error.retryAfter = response.headers.get('Retry-After')
          throw error
        }
        return result
      })
      .then(data => { if (current === sequence.current) setState({ status: 'ready', data, error: '' }) })
      .catch(error => {
        if (error.name !== 'AbortError' && current === sequence.current) {
          setState({ status: error.rateLimited ? 'rate-limit' : 'error', data: null,
            error: error.rateLimited ? `GitHub rate limit reached. Try again in about ${error.retryAfter || 60} seconds.` : error.message })
        }
      })
    return () => controller.abort()
  }, [tab, filters, page])

  function update(name, value) { setDraft(current => ({ ...current, [name]: value })) }
  function submit(event) { event.preventDefault(); setPage(1); setFilters({ ...draft }) }
  function selectTab(next) { setTab(next); setPage(1); setFilters({ ...draft, sort: next === 'repositories' ? 'best_match' : 'opportunity' }); setDraft(current => ({ ...current, sort: next === 'repositories' ? 'best_match' : 'opportunity' })) }

  return <section className="mt-12" aria-label="Discover public contribution opportunities">
    <div className="flex flex-wrap items-end justify-between gap-3"><div><p className="text-sm font-semibold uppercase tracking-widest text-sky-600">Discover</p><h2 className="mt-1 text-3xl font-bold">Find a place to contribute</h2></div><p className="max-w-sm text-sm text-slate-500">Public GitHub results. Scores rank a limited candidate pool and estimate suitability.</p></div>
    <div className="mt-6 flex gap-2" role="tablist" aria-label="Discovery type">
      {['issues', 'repositories'].map(name => <button key={name} type="button" role="tab" aria-selected={tab === name} onClick={() => selectTab(name)} className={`rounded-full px-5 py-2 font-medium capitalize ${tab === name ? 'bg-sky-600 text-white' : 'bg-sky-50 text-sky-800 hover:bg-sky-100'}`}>{name}</button>)}
    </div>
    <form onSubmit={submit} className="mt-5 rounded-2xl border border-sky-100 bg-sky-50 p-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium">Search keywords or owner/repository<input aria-label="Search keywords or owner/repository" maxLength="120" value={draft.q} onChange={event => update('q', event.target.value)} placeholder="e.g. Python beginner bug" className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2" /></label>
        <label className="text-sm font-medium">Programming language<select value={draft.language} onChange={event => update('language', event.target.value)} className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2">{languages.map(value => <option key={value} value={value}>{value || 'Any language'}</option>)}</select></label>
        {tab === 'issues' && <>
          <label className="text-sm font-medium">Contribution type<select value={draft.contribution_type} onChange={event => update('contribution_type', event.target.value)} className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2">{kinds.map(value => <option key={value} value={value}>{value === 'any' ? 'Any type' : value}</option>)}</select></label>
          <label className="text-sm font-medium">Issue text language<select value={draft.text_language} onChange={event => update('text_language', event.target.value)} className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2"><option value="english">English first</option><option value="all">All languages</option></select></label>
          <label className="text-sm font-medium">Created within<select value={draft.max_age_days} onChange={event => update('max_age_days', event.target.value)} className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2"><option value="">Any age</option><option value="30">30 days</option><option value="90">90 days</option><option value="365">1 year</option></select></label>
          <label className="text-sm font-medium">Active within<select value={draft.active_within_days} onChange={event => update('active_within_days', event.target.value)} className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2"><option value="">Any time</option><option value="30">30 days</option><option value="90">90 days</option><option value="365">1 year</option></select></label>
          <label className="text-sm font-medium">Maximum comments<select value={draft.max_comments} onChange={event => update('max_comments', event.target.value)} className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2"><option value="">Any</option><option value="0">0</option><option value="5">5</option><option value="20">20</option></select></label>
          <div className="flex flex-wrap items-center gap-5 text-sm"><label className="flex items-center gap-2"><input type="checkbox" checked={draft.beginner} onChange={event => update('beginner', event.target.checked)} />Beginner labels</label><label className="flex items-center gap-2"><input type="checkbox" checked={draft.unassigned} onChange={event => update('unassigned', event.target.checked)} />Unassigned</label></div>
        </>}
        <label className="text-sm font-medium">Sort by<select value={draft.sort} onChange={event => update('sort', event.target.value)} className="mt-1 w-full rounded-lg border border-sky-200 bg-white p-2">{(tab === 'issues' ? [['opportunity', 'Opportunity score'], ['beginner', 'Beginner suitability'], ['newest', 'Newest'], ['recently_updated', 'Recently updated'], ['least_discussion', 'Least discussion']] : [['best_match', 'Best match'], ['stars', 'Stars'], ['recently_updated', 'Recently updated']]).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      </div>
      <button type="submit" className="mt-5 rounded-lg bg-sky-600 px-6 py-2 font-semibold text-white hover:bg-sky-700">Search {tab}</button>
    </form>
    <div aria-live="polite" className="mt-6">
      {state.status === 'loading' && <p className="rounded-xl bg-sky-50 p-5 text-slate-700">Searching public GitHub results…</p>}
      {(state.status === 'error' || state.status === 'rate-limit') && <div className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-amber-900"><p>{state.error}</p><button className="mt-2 font-semibold underline" onClick={() => setFilters({ ...filters })}>Try again</button></div>}
      {state.status === 'ready' && <>
        {!state.data.items.length ? <p className="rounded-xl bg-sky-50 p-5 text-slate-700">No matching public results in this candidate pool. Try broader filters or different keywords.</p> : <div className="grid gap-4">{state.data.items.map(item => tab === 'issues' ? createElement(IssueCard, { key: item.url, issue: item }) : createElement(RepoCard, { key: item.url, repo: item }))}</div>}
        <div className="mt-5 flex items-center gap-4"><button type="button" disabled={page === 1} onClick={() => setPage(value => value - 1)} className="rounded-lg border border-sky-200 px-4 py-2 disabled:opacity-40">Previous</button><span>Page {page}</span><button type="button" disabled={!state.data.pagination.has_next} onClick={() => setPage(value => value + 1)} className="rounded-lg border border-sky-200 px-4 py-2 disabled:opacity-40">Next</button></div>
        <p className="mt-4 text-xs text-slate-500">{state.data.limitations.join(' ')}</p>
      </>}
    </div>
  </section>
}
