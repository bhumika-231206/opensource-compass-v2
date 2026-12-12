import { useEffect, useState } from 'react'
import { issueInput } from './workspace'

const statusLabels = {
  interested: 'Interested', exploring: 'Exploring', in_progress: 'In progress',
  pull_request_submitted: 'Pull request submitted', under_review: 'Under review',
  completed: 'Completed', on_hold: 'On hold',
}
const types = ['bugs', 'documentation', 'features', 'testing', 'accessibility', 'performance']
const date = value => value ? new Date(value).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : '—'
const heading = (eyebrow, title, description) => <div className="page-heading"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div>
function Empty({ title, text, onDiscover }) { return <div className="feedback-panel"><h3>{title}</h3><p>{text}</p><button className="button button-secondary" onClick={onDiscover}>Explore issues</button></div> }
function IssueLink({ item }) { return <a href={item.url} target="_blank" rel="noopener noreferrer">{item.title} ↗</a> }

export function Dashboard({ workspace, onDiscover }) {
  const data = workspace.dashboard
  if (workspace.loading || !data) return <section className="page-section">{heading('YOUR WORKSPACE', 'Dashboard', 'Your contribution progress at a glance.')}<p>{workspace.loading ? 'Loading dashboard…' : 'Dashboard unavailable.'}</p></section>
  const cards = [['Bookmarks', data.total_bookmarks], ['Tracked', data.tracked_contributions], ['Active', data.active_contributions], ['Completed', data.completed_contributions]]
  return <section className="page-section">{heading('YOUR WORKSPACE', 'Dashboard', 'Your contribution progress at a glance. All figures come from your saved workspace.')}
    <div className="metric-grid">{cards.map(([label, value]) => <div className="metric-card" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div>
    <div className="workspace-grid"><div className="workspace-panel"><h2>Status distribution</h2>{data.tracked_contributions ? <ul className="distribution">{Object.entries(statusLabels).map(([key, label]) => <li key={key}><span>{label}</span><strong>{data.status_distribution[key]}</strong><div className="bar"><i style={{ width: `${100 * data.status_distribution[key] / data.tracked_contributions}%` }}/></div></li>)}</ul> : <Empty title="No contributions yet" text="Track an issue to see your progress here." onDiscover={onDiscover}/>}</div>
    <div className="workspace-panel"><h2>Recent activity</h2>{data.recent_activity.length ? <ul className="activity-list">{data.recent_activity.map(event => <li key={event.id}><strong>{event.title}</strong><span>{event.action === 'bookmarked' ? 'Bookmarked issue' : event.action === 'created' ? 'Started tracking' : event.action === 'deleted' ? 'Stopped tracking' : `Updated to ${statusLabels[event.status]}`} · {date(event.created_at)}</span></li>)}</ul> : <p className="muted">Your saved issues and contribution changes will appear here.</p>}</div></div>
    <p className="manual-label">Contribution statuses are recorded by you. They are not verified GitHub activity.</p>
  </section>
}

export function Bookmarks({ workspace, onDiscover, onContributions }) {
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState('newest')
  const [filter, setFilter] = useState('all')
  const [editing, setEditing] = useState(null)
  const [notes, setNotes] = useState('')
  const tracked = new Set(workspace.contributions.map(item => item.github_issue_id))
  const list = workspace.bookmarks.filter(item => `${item.title} ${item.repository} ${item.notes}`.toLowerCase().includes(query.toLowerCase()) && (filter === 'all' || (filter === 'tracked') === tracked.has(item.github_issue_id)))
    .sort((a, b) => sort === 'oldest' ? a.created_at.localeCompare(b.created_at) : sort === 'title' ? a.title.localeCompare(b.title) : b.created_at.localeCompare(a.created_at))
  async function remove(item) { if (window.confirm(`Remove bookmark “${item.title}”?`)) await workspace.mutate(`/bookmarks/${item.id}`, { method: 'DELETE' }, 'Bookmark removed.') }
  async function track(item) {
    if (tracked.has(item.github_issue_id)) { onContributions(); return }
    const saved = await workspace.mutate('/contributions', { method: 'POST', body: { ...issueInput(item), status: 'interested' } }, 'Contribution added.')
    if (saved) onContributions()
  }
  return <section className="page-section">{heading('YOUR WORKSPACE', 'Bookmarks', 'Keep promising GitHub issues close, with your own notes.')}
    <div className="workspace-toolbar"><label>Search bookmarks<input value={query} onChange={event => setQuery(event.target.value)} placeholder="Title, repository or note"/></label><label>Show<select value={filter} onChange={event => setFilter(event.target.value)}><option value="all">All issues</option><option value="tracked">Tracked</option><option value="untracked">Not tracked</option></select></label><label>Sort<select value={sort} onChange={event => setSort(event.target.value)}><option value="newest">Newest saved</option><option value="oldest">Oldest saved</option><option value="title">Title</option></select></label></div>
    {workspace.loading ? <p>Loading bookmarks…</p> : !workspace.bookmarks.length ? <Empty title="No bookmarks yet" text="Save an issue from Discover to build your shortlist." onDiscover={onDiscover}/> : !list.length ? <div className="feedback-panel"><h3>No matching bookmarks</h3><p>Try another search or filter.</p></div> : <div className="workspace-list">{list.map(item => <article className="workspace-item" key={item.id}><span className="eyebrow">{item.repository} · #{item.issue_number}</span><h2><IssueLink item={item}/></h2><p className="muted">Saved {date(item.created_at)}</p>{editing === item.id ? <form onSubmit={async event => { event.preventDefault(); if (await workspace.mutate(`/bookmarks/${item.id}`, { method: 'PATCH', body: { notes } }, 'Bookmark note saved.')) setEditing(null) }}><label>Personal note<textarea maxLength={10000} value={notes} onChange={event => setNotes(event.target.value)}/></label><div className="workspace-actions"><button className="button button-primary" disabled={workspace.pending}>Save note</button><button type="button" className="text-button" onClick={() => setEditing(null)}>Cancel</button></div></form> : item.notes && <p className="item-notes">{item.notes}</p>}<div className="workspace-actions"><button className="text-button" disabled={workspace.pending} onClick={() => { setEditing(item.id); setNotes(item.notes) }}>Edit note</button><button className="text-button" disabled={workspace.pending} onClick={() => track(item)}>{tracked.has(item.github_issue_id) ? 'View tracking' : 'Start tracking'}</button><button className="text-button delete" disabled={workspace.pending} onClick={() => remove(item)}>Remove</button></div></article>)}</div>}
  </section>
}

export function Contributions({ workspace, onDiscover }) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [sort, setSort] = useState('recent')
  const [editing, setEditing] = useState(null)
  const [draft, setDraft] = useState({ status: 'interested', notes: '', pull_request_url: '' })
  const list = workspace.contributions.filter(item => `${item.title} ${item.repository} ${item.notes}`.toLowerCase().includes(query.toLowerCase()) && (filter === 'all' || item.status === filter))
    .sort((a, b) => sort === 'oldest' ? a.created_at.localeCompare(b.created_at) : sort === 'title' ? a.title.localeCompare(b.title) : b.updated_at.localeCompare(a.updated_at))
  function edit(item) { setEditing(item.id); setDraft({ status: item.status, notes: item.notes, pull_request_url: item.pull_request_url || '' }) }
  async function remove(item) { if (window.confirm(`Delete tracking for “${item.title}”? Its activity history will remain.`)) await workspace.mutate(`/contributions/${item.id}`, { method: 'DELETE' }, 'Contribution tracking deleted.') }
  return <section className="page-section">{heading('YOUR WORKSPACE', 'Contributions', 'Track your own progress. These statuses are manual records, not verified GitHub outcomes.')}
    <div className="workspace-toolbar"><label>Search contributions<input value={query} onChange={event => setQuery(event.target.value)} placeholder="Title, repository or note"/></label><label>Status<select value={filter} onChange={event => setFilter(event.target.value)}><option value="all">All statuses</option>{Object.entries(statusLabels).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label><label>Sort<select value={sort} onChange={event => setSort(event.target.value)}><option value="recent">Recently updated</option><option value="oldest">Oldest created</option><option value="title">Title</option></select></label></div>
    {workspace.loading ? <p>Loading contributions…</p> : !workspace.contributions.length ? <Empty title="Nothing tracked yet" text="Choose an issue in Discover and start tracking it." onDiscover={onDiscover}/> : !list.length ? <div className="feedback-panel"><h3>No matching contributions</h3><p>Try another search or status.</p></div> : <div className="workspace-list">{list.map(item => <article className="workspace-item" key={item.id}><div className="item-top"><span className="eyebrow">{item.repository} · #{item.issue_number}</span><span className="status-pill">{statusLabels[item.status]}</span></div><h2><IssueLink item={item}/></h2><p className="muted">Created {date(item.created_at)} · Updated {date(item.updated_at)} · Manually recorded</p>{item.notes && editing !== item.id && <p className="item-notes">{item.notes}</p>}{item.pull_request_url && editing !== item.id && <p><a href={item.pull_request_url} target="_blank" rel="noopener noreferrer">Open pull request ↗</a></p>}
      {editing === item.id && <form className="workspace-form" onSubmit={async event => { event.preventDefault(); if (await workspace.mutate(`/contributions/${item.id}`, { method: 'PATCH', body: draft }, 'Contribution updated.')) setEditing(null) }}><label>Status<select value={draft.status} onChange={event => setDraft(current => ({ ...current, status: event.target.value }))}>{Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label><label>Personal notes<textarea maxLength={10000} value={draft.notes} onChange={event => setDraft(current => ({ ...current, notes: event.target.value }))}/></label><label>Pull request URL (optional)<input type="url" value={draft.pull_request_url} onChange={event => setDraft(current => ({ ...current, pull_request_url: event.target.value }))} placeholder="https://github.com/owner/repo/pull/123"/></label><div className="workspace-actions"><button className="button button-primary" disabled={workspace.pending}>Save changes</button><button type="button" className="text-button" onClick={() => setEditing(null)}>Cancel</button></div></form>}
      <div className="workspace-actions"><button className="text-button" disabled={workspace.pending} onClick={() => edit(item)}>Edit progress</button><button className="text-button delete" disabled={workspace.pending} onClick={() => remove(item)}>Delete</button></div></article>)}</div>}
    <div className="workspace-panel history-panel"><h2>Contribution history</h2>{workspace.history.length ? <ul className="activity-list">{workspace.history.map(event => <li key={event.id}><strong>{event.title}</strong><span>{event.action} · {statusLabels[event.status]} · {date(event.created_at)}</span></li>)}</ul> : <p className="muted">Status changes will appear here.</p>}</div>
  </section>
}

const defaultPreferences = { languages: [], skills: [], experience_level: 'unspecified', contribution_types: [], beginner_friendly: false, unassigned_only: false }
export function Profile({ user, workspace }) {
  const [draft, setDraft] = useState(defaultPreferences)
  const [languagesText, setLanguagesText] = useState('')
  const [skillsText, setSkillsText] = useState('')
  useEffect(() => { if (workspace.preferences) { const timer = window.setTimeout(() => { setDraft(workspace.preferences); setLanguagesText(workspace.preferences.languages.join(', ')); setSkillsText(workspace.preferences.skills.join(', ')) }, 0); return () => window.clearTimeout(timer) } }, [workspace.preferences])
  function change(key, value) { setDraft(current => ({ ...current, [key]: value })) }
  async function save(event) {
    event.preventDefault()
    const body = { languages: languagesText.split(',').map(item => item.trim()).filter(Boolean),
      skills: skillsText.split(',').map(item => item.trim()).filter(Boolean),
      experience_level: draft.experience_level, contribution_types: draft.contribution_types,
      beginner_friendly: draft.beginner_friendly, unassigned_only: draft.unassigned_only }
    await workspace.mutate('/preferences', { method: 'PUT', body }, 'Preferences saved.')
  }
  async function reset() {
    if (!window.confirm('Reset your contribution preferences?')) return
    if (await workspace.mutate('/preferences', { method: 'DELETE' }, 'Preferences reset.')) {
      setDraft(defaultPreferences); setLanguagesText(''); setSkillsText('')
    }
  }
  return <section className="page-section">{heading('YOUR WORKSPACE', 'Profile', 'Your GitHub identity and contribution preferences.')}
    <div className="account-panel">{user.avatar_url && <img src={user.avatar_url} referrerPolicy="no-referrer" alt=""/>}<div><span className="eyebrow">SIGNED IN WITH GITHUB</span><h2>{user.username}</h2><p>Your workspace belongs to this account.</p></div></div>
    <div className="workspace-panel profile-panel"><h2>Preferences</h2><p className="muted">These preferences personalize the For You tab. Universal discovery keeps its own filters and ranking.</p>{workspace.loading ? <p>Loading preferences…</p> : <form className="workspace-form" onSubmit={save}><label>Preferred languages<input maxLength={1000} value={languagesText} onChange={event => setLanguagesText(event.target.value)} placeholder="Python, TypeScript"/><small>Separate with commas; up to 20.</small></label><label>Technical skills<input maxLength={1000} value={skillsText} onChange={event => setSkillsText(event.target.value)} placeholder="Testing, documentation"/><small>Separate with commas; up to 20.</small></label><label>Experience level<select value={draft.experience_level} onChange={event => change('experience_level', event.target.value)}><option value="unspecified">Not specified</option><option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option></select></label><fieldset><legend>Preferred contribution types</legend><div className="checkbox-grid">{types.map(type => <label key={type}><input type="checkbox" checked={draft.contribution_types.includes(type)} onChange={event => change('contribution_types', event.target.checked ? [...draft.contribution_types, type] : draft.contribution_types.filter(value => value !== type))}/>{type}</label>)}</div></fieldset><label className="inline-check"><input type="checkbox" checked={draft.beginner_friendly} onChange={event => change('beginner_friendly', event.target.checked)}/>Prefer beginner-friendly issues</label><label className="inline-check"><input type="checkbox" checked={draft.unassigned_only} onChange={event => change('unassigned_only', event.target.checked)}/>Prefer unassigned issues</label><div className="workspace-actions"><button className="button button-primary" disabled={workspace.pending}>Save preferences</button><button type="button" className="button button-secondary" disabled={workspace.pending} onClick={reset}>Reset preferences</button></div></form>}</div>
  </section>
}
