import { useCallback, useEffect, useState } from 'react'
import AuthControls from './AuthControls'
import PrivateNotes from './PrivateNotes'
import Discovery from './Discovery'
import { useWorkspace } from './workspace'
import { Bookmarks, Contributions, Dashboard, Profile } from './WorkspacePages'

function CompassMark() {
  return <svg className="brand-mark" viewBox="0 0 40 40" fill="none" aria-hidden="true"><circle cx="20" cy="20" r="17" stroke="currentColor" strokeWidth="2"/><circle cx="20" cy="20" r="2" fill="currentColor"/><path d="m24.5 15.5-3 6-6 3 3-6 6-3Z" fill="currentColor"/><path d="M20 4v5M20 31v5M4 20h5M31 20h5" stroke="currentColor" strokeWidth="2" strokeLinecap="round"/></svg>
}

export default function App() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light')
  const [view, setView] = useState('discover')
  const [menuOpen, setMenuOpen] = useState(false)
  const [info, setInfo] = useState(null)
  const [status, setStatus] = useState('loading')
  const [databaseStatus, setDatabaseStatus] = useState('loading')
  const [user, setUser] = useState(null)
  const expireSession = useCallback(() => { setUser(null); setView('discover') }, [])
  const workspace = useWorkspace(user, expireSession)
  const labels = { discover: 'Discover', dashboard: 'Dashboard', bookmarks: 'Bookmarks', contributions: 'Contributions', notes: 'My Notes', profile: 'Profile' }

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([fetch('/api/info', { signal: controller.signal }), fetch('/api/health', { signal: controller.signal })])
      .then(async ([project, health]) => {
        if (!project.ok || !health.ok) throw new Error('unavailable')
        const [details, result] = await Promise.all([project.json(), health.json()])
        if (result.status !== 'ok') throw new Error('unavailable')
        setInfo(details); setStatus('connected')
      }).catch(error => { if (error.name !== 'AbortError') setStatus('unavailable') })
    fetch('/api/ready', { signal: controller.signal })
      .then(async response => response.ok && (await response.json()).status === 'ready')
      .then(ready => setDatabaseStatus(ready ? 'connected' : 'unavailable'))
      .catch(error => { if (error.name !== 'AbortError') setDatabaseStatus('unavailable') })
    return () => controller.abort()
  }, [])

  function toggleTheme() {
    const next = theme === 'light' ? 'dark' : 'light'
    document.documentElement.dataset.theme = next
    localStorage.setItem('compass-theme', next)
    setTheme(next)
  }
  function navigate(next) { setView(next); setMenuOpen(false); window.scrollTo(0, 0) }

  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside className={`sidebar ${menuOpen ? 'sidebar-open' : ''}`} aria-label="Primary navigation">
      <div className="brand"><CompassMark/><div><strong>OpenSource<br/>Compass</strong><span>Find your next contribution</span></div></div>
      <div className="sidebar-label">WORKSPACE</div>
      <nav className="side-nav" aria-label="Main">
        <button className={view === 'discover' ? 'nav-item selected' : 'nav-item'} onClick={() => navigate('discover')} aria-current={view === 'discover' ? 'page' : undefined}><span aria-hidden="true">⌕</span> Discover</button>
        {user && <button className={view === 'dashboard' ? 'nav-item selected' : 'nav-item'} onClick={() => navigate('dashboard')} aria-current={view === 'dashboard' ? 'page' : undefined}><span aria-hidden="true">▦</span> Dashboard</button>}
        {user && <button className={view === 'bookmarks' ? 'nav-item selected' : 'nav-item'} onClick={() => navigate('bookmarks')} aria-current={view === 'bookmarks' ? 'page' : undefined}><span aria-hidden="true">☆</span> Bookmarks</button>}
        {user && <button className={view === 'contributions' ? 'nav-item selected' : 'nav-item'} onClick={() => navigate('contributions')} aria-current={view === 'contributions' ? 'page' : undefined}><span aria-hidden="true">◷</span> Contributions</button>}
        {user && <button className={view === 'notes' ? 'nav-item selected' : 'nav-item'} onClick={() => navigate('notes')} aria-current={view === 'notes' ? 'page' : undefined}><span aria-hidden="true">▤</span> My Notes</button>}
        {user && <button className={view === 'profile' ? 'nav-item selected' : 'nav-item'} onClick={() => navigate('profile')} aria-current={view === 'profile' ? 'page' : undefined}><span aria-hidden="true">◉</span> Profile</button>}
      </nav>
      <div className="sidebar-bottom"><span className="eyebrow">SYSTEM STATUS</span><div className="status-line"><span className={`status-dot ${status}`}/><span>API {status}</span></div><div className="status-line"><span className={`status-dot ${databaseStatus}`}/><span>Database {databaseStatus}</span></div>{info?.version && <small>Version {info.version}</small>}</div>
    </aside>
    {menuOpen && <button className="mobile-scrim" aria-label="Close navigation" onClick={() => setMenuOpen(false)}/>}
    <div className="app-main">
      <header className="topbar"><div className="topbar-left"><button className="icon-button menu-button" aria-label="Open navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen(true)}>☰</button><span className="breadcrumb">Workspace <span aria-hidden="true">/</span> <strong>{labels[view]}</strong></span></div><div className="topbar-actions"><button className="icon-button theme-toggle" onClick={toggleTheme} aria-label={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`} title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}>{theme === 'light' ? '☾' : '☀'}</button><AuthControls user={user} onUserChange={setUser} onSignOut={() => navigate('discover')}/></div></header>
      <main id="main-content" className="content">
        {(workspace.message || workspace.error) && <div className="workspace-flash" role={workspace.error ? 'alert' : 'status'}>{workspace.error || workspace.message}</div>}
        <div hidden={view !== 'discover'}><Discovery onPreferences={() => navigate('profile')} user={user} workspace={workspace} onBookmarks={() => navigate('bookmarks')} onContributions={() => navigate('contributions')}/></div>
        {user && view === 'dashboard' && <Dashboard workspace={workspace} onDiscover={() => navigate('discover')}/>}
        {user && view === 'bookmarks' && <Bookmarks workspace={workspace} onDiscover={() => navigate('discover')} onContributions={() => navigate('contributions')}/>}
        {user && view === 'contributions' && <Contributions workspace={workspace} onDiscover={() => navigate('discover')}/>}
        {user && view === 'notes' && <PrivateNotes key={user.username} onSessionExpired={expireSession}/>}
        {user && view === 'profile' && <Profile user={user} workspace={workspace}/>}
      </main>
    </div>
  </div>
}
