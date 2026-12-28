import { useEffect, useRef, useState } from 'react';
import { getHealth } from './api/health';
import { getRuntime } from './api/knowledge';
import { toolHistory } from './api/tools';
import { useIncidents } from './hooks/useIncidents';
import { useSnapshot } from './hooks/useSnapshot';
import { WorkflowContent } from './components/WorkflowPanel';
import KnowledgePanel from './components/KnowledgePanel';
import ToolPanel from './components/ToolPanel';
import ApprovalControls from './components/ApprovalControls';
import WorkflowGraph from './dashboard/WorkflowGraph';
import { Badge, Comparison, Empty, IncidentTable, MemoryView, MetricCharts, ProviderView, Reports, SummaryCards, ToolActivity } from './dashboard/DataViews';
import { analytics, label } from './dashboard/model';
import { currentUser, logout } from './api/auth';
import Login from './components/Login';

export const pages = [
  ['overview', 'Overview', '01'], ['incidents', 'Incident Management', '02'],
  ['agents', 'Agent Orchestration', '03'], ['infrastructure', 'Infrastructure Monitoring', '04'],
  ['knowledge', 'Knowledge Base', '05'], ['tools', 'MCP Tool Registry', '06'],
  ['approvals', 'Human Approval Center', '07'], ['reports', 'Reports and Analytics', '08'], ['settings', 'Settings', '09'],
];
const runtimeValid = data => typeof data?.provider === 'string' && ['live_llm', 'deterministic_mock'].includes(data?.mode);
const historyValid = data => Array.isArray(data?.events);
function readRoute() {
  const [page, id] = location.hash.replace(/^#\/?/, '').split('/');
  try { return { page: pages.some(row => row[0] === page) ? page : 'overview', id: id ? decodeURIComponent(id) : '' }; }
  catch { return { page: 'incidents', id: '' }; }
}
function initialTheme() { try { return localStorage.getItem('opspilot-theme') === 'light' ? 'light' : 'dark'; } catch { return 'dark'; } }

export default function App() {
  const authRequired = import.meta.env.MODE !== 'test';
  const [user, setUser] = useState(authRequired ? null : { username: 'test', role: 'Admin' });
  const [authLoading, setAuthLoading] = useState(authRequired);
  const [health, setHealth] = useState(null);
  const [status, setStatus] = useState('loading');
  const [attempt, setAttempt] = useState(0);
  const [route, setRoute] = useState(readRoute);
  const [menu, setMenu] = useState(false);
  const [theme, setTheme] = useState(initialTheme);
  const [polling, setPolling] = useState(true);
  const [creating, setCreating] = useState(false);
  const heading = useRef(null);
  const store = useIncidents();
  const runtime = useSnapshot(getRuntime, runtimeValid, polling && !store.busy);
  const activity = useSnapshot(toolHistory, historyValid, polling && !store.busy);
  const current = pages.find(row => row[0] === route.page);
  useEffect(() => {
    if (!authRequired) return undefined;
    currentUser().then(result => setUser(result.user)).catch(() => setUser(null)).finally(() => setAuthLoading(false));
  }, [authRequired]);
  const stats = analytics(store.items);
  useEffect(() => {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8000);
    let active = true;
    setStatus('loading');
    getHealth(controller.signal).then(data => { if (active) { setHealth(data); setStatus('connected'); } })
      .catch(() => { if (active) setStatus('offline'); }).finally(() => clearTimeout(timeout));
    return () => { active = false; clearTimeout(timeout); controller.abort(); };
  }, [attempt]);
  useEffect(() => {
    const update = () => { setRoute(readRoute()); setMenu(false); };
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, []);
  useEffect(() => {
    if (route.page === 'incidents' && route.id) store.setSelectedId(route.id);
    heading.current?.focus();
  }, [route.page, route.id]); // Selection does not trigger another network request.
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem('opspilot-theme', theme); } catch { /* Theme still works without storage. */ }
  }, [theme]);
  useEffect(() => {
    if (!polling) return;
    const timer = setInterval(() => {
      if (document.visibilityState !== 'hidden' && !store.busy && !store.needsRefresh) store.refresh();
    }, 30000);
    return () => clearInterval(timer);
  }, [polling, store.busy, store.needsRefresh, store.refresh]);
  if (authLoading) return <main className="login-shell"><p>Checking authentication…</p></main>;
  if (!user) return <Login onAuthenticated={setUser} />;
  function go(page, id = '') {
    location.hash = `/${page}${id ? `/${encodeURIComponent(id)}` : ''}`;
    setRoute({ page, id }); setMenu(false);
    if (id) store.setSelectedId(id);
  }
  const openIncident = id => { setCreating(false); go('incidents', id); };
  const selector = <label className="incident-selector">Inspect incident<select value={store.selectedId} onChange={event => store.setSelectedId(event.target.value)}><option value="">Select an incident</option>{store.items.map(item => <option value={item.id} key={item.id}>{item.title} · {label(item.status)}</option>)}</select></label>;
  return <div className="app-shell" onKeyDown={event => { if (event.key === 'Escape') setMenu(false); }}>
    <a className="skip-link" href="#main-content" onClick={event => { event.preventDefault(); document.getElementById('main-content')?.focus(); }}>Skip to content</a>
    <aside className={`sidebar ${menu ? 'is-open' : ''}`} id="primary-sidebar">
      <a className="brand" href="#/overview" onClick={() => go('overview')}><span className="brand-mark">O<span /></span><span>OpsPilot<span className="brand-ai"> AI</span><small>OPERATIONS WORKSPACE</small></span></a>
      <div className="workspace-switch"><span className="workspace-avatar">L</span><div>Local workspace<small>Development environment</small></div><span className="status-dot" /></div>
      <p className="nav-label">COMMAND CENTER</p>
      <nav aria-label="Primary navigation">{pages.map(([id, title, glyph]) => <a href={`#/${id}`} key={id} aria-current={route.page === id ? 'page' : undefined} onClick={() => go(id)}><span className="nav-glyph" aria-hidden="true">{glyph}</span>{title}{id === 'approvals' && store.available && stats.approvals > 0 && <span className="nav-count">{stats.approvals}</span>}</a>)}</nav>
      <div className="sidebar-note"><span className="micro-tag">SIMULATION ONLY</span><p>Human-governed operations.<br />No real infrastructure changes.</p><small>Local development · Phase 6</small></div>
    </aside>
    {menu && <button className="nav-backdrop" aria-label="Close navigation" onClick={() => setMenu(false)} />}
    <div className="workspace-body">
      <header className="topbar"><div className="breadcrumb-row"><button className="menu-toggle" aria-expanded={menu} aria-controls="primary-sidebar" aria-label={menu ? 'Close menu' : 'Open navigation'} onClick={() => setMenu(value => !value)}>☰</button><nav aria-label="Breadcrumb"><a href="#/overview">Workspace</a><span>/</span><strong>{current[1]}</strong>{route.id && <><span>/</span><span>{route.id.slice(0, 8)}</span></>}</nav></div>
        <div className="topbar-actions"><span className="environment-label"><span className={`status-dot ${status === 'connected' ? '' : 'offline'}`} />Local API</span><button aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`} onClick={() => setTheme(value => value === 'dark' ? 'light' : 'dark')}>{theme === 'dark' ? 'Light mode' : 'Dark mode'}</button><span className="workspace-avatar" aria-label={`${user.username}, ${user.role}`}>{user.username.slice(0, 2).toUpperCase()}</span><button onClick={async () => { await logout(); setUser(null); }}>Sign out</button></div></header>
      <main id="main-content" className="main-content" tabIndex={-1}>
        <div className="page-heading"><div><p className="eyebrow">OPS WORKSPACE / {current[2]}</p><h1 ref={heading} tabIndex={-1}>{current[1]}</h1><p className="page-description">{route.page === 'overview' ? 'Your operations, in focus. Evidence-led response with human oversight.' : 'Simulated operations. Authoritative backend snapshots. Explicit human control.'}</p></div><div className="button-row"><button disabled={store.busy} onClick={() => { store.refresh(); activity.refresh(); runtime.refresh(); }}>Refresh data</button><button className="primary" onClick={() => { setCreating(true); store.setSelectedId(''); go('incidents'); }}>+ New incident</button></div></div>
        <section className="health-strip" aria-label="System health"><div role="status"><span className={`status-dot ${status === 'connected' ? '' : 'offline'}`} /><strong>{status === 'loading' ? 'Connecting to backend' : status === 'connected' ? 'Backend is healthy' : 'Backend is unavailable'}</strong></div><span>{status === 'connected' ? `API ${health.version}` : 'Health check pending or unavailable'}</span><span className="micro-tag">{runtime.data ? label(runtime.data.mode) : 'Provider unavailable'}</span><button disabled={status === 'loading'} onClick={() => setAttempt(value => value + 1)}>Refresh status</button></section>
        <div className="sync-bar"><span>{store.updated ? `Incident snapshot ${store.updated.toLocaleTimeString()}` : 'No incident snapshot yet'} · {polling ? '30-second polling' : 'Manual refresh'} · {`SSE ${store.streamStatus}`}</span><label><input type="checkbox" checked={polling} onChange={event => setPolling(event.target.checked)} />Auto-refresh reads</label></div>
        {store.error && route.page !== 'incidents' && <div className="error-banner" role="alert">{store.error} {store.available && 'Showing the last successful snapshot.'}<button disabled={store.busy} onClick={store.refresh}>Retry incidents</button></div>}
        {store.busy && <p className="loading-message" aria-live="polite">Synchronizing incident state… Selected-incident progress updates through SSE.</p>}
        {route.page === 'overview' && <><SummaryCards items={store.items} available={store.available} /><div className="overview-callout"><div><span className="status-dot" /><strong>Human oversight is built in</strong><p>{store.available ? `${stats.approvals} plans awaiting a version-bound decision.` : 'Pending approval count unavailable.'}</p></div><button onClick={() => go('approvals')}>Review approvals →</button></div><MetricCharts items={store.items} /><div className="overview-bottom"><IncidentTable items={store.items} compact onOpen={openIncident} /><ToolActivity events={activity.data?.events ?? null} error={activity.error} onRetry={activity.refresh} /></div><section className="card"><h2>Agent readiness</h2><p>Eight configured agents · {store.items.filter(item => item.status === 'running').length} incidents reported running in the latest snapshot. Select an incident to follow node updates through SSE.</p><button onClick={() => go('agents')}>Inspect orchestration →</button></section></>}
        {route.page === 'incidents' && <><IncidentTable items={store.items} onOpen={openIncident} />{route.id && !store.selected && !store.busy && <Empty>Incident not found in the current backend snapshot. Refresh to check its state.</Empty>}
          <WorkflowContent persistence={runtime.data?.persistence_backend} store={store} showCreate={creating || (!route.id && !store.items.length)} showSelect={false} />{store.selected && <Comparison incident={store.selected} baseline={store.baselines[store.selected.id]} />}</>}
        {route.page === 'agents' && <>{selector}<WorkflowGraph incident={store.selected} events={activity.data?.events ?? []} />{activity.error && <p role="alert">Tool history unavailable: {activity.error}</p>}{store.selected && <WorkflowContent persistence={runtime.data?.persistence_backend} store={store} showCreate={false} showSelect={false} />}</>}
        {route.page === 'infrastructure' && <><div className="notice">Simulator observations only. No host telemetry, production monitoring or metric time-series is connected. Each chart shows up to six observed incident snapshots.</div><MetricCharts items={store.items} />{selector}{store.selected && <Comparison incident={store.selected} baseline={store.baselines[store.selected.id]} />}</>}
        {route.page === 'knowledge' && <><div className="section-heading"><div><p className="eyebrow">SEMANTIC MEMORY</p><h2>Runbooks & retrieval</h2></div><span className="micro-tag">LOCAL CHROMA + MINILM</span></div><KnowledgePanel /><MemoryView items={store.items} /></>}
        {route.page === 'tools' && <ToolPanel incidents={store.items} />}
        {route.page === 'approvals' && <><div className="notice">Review evidence and the exact plan version. Approval applies only to simulated actions; revised plans need a fresh decision.</div>{!store.available ? <Empty>Pending approvals unavailable until incidents load.</Empty> : !stats.approvals ? <Empty>No remediation plans awaiting approval.</Empty> : store.items.filter(item => item.status === 'awaiting_approval').map(item => <section className="card" key={item.id}><div className="section-heading"><h2>{item.title}</h2><Badge value={item.status} /></div><p className="muted">{item.provider} · {label(item.scenario)} · Plan v{item.plan_version} · Attempt {item.attempts}/{item.max_attempts}</p><p>{item.diagnosis || 'Diagnosis unavailable'}</p><ul>{item.diagnosis_evidence?.map((text, i) => <li key={i}>{text}</li>)}</ul><ol>{item.plan.map(step => <li key={step.action}><code>{step.action}</code> — {step.description}</li>)}</ol><p>{item.plan_rationale}</p><small>Citations: {item.plan_sources?.join(', ') || 'None'}</small><button className="text-button" onClick={() => openIncident(item.id)}>Review full incident evidence →</button><ApprovalControls incident={item} busy={store.busy} blocked={store.needsRefresh} act={store.act} /></section>)}</>}
        {route.page === 'reports' && <Reports items={store.items} available={store.available} onOpen={openIncident} />}
        {route.page === 'settings' && <><ProviderView runtime={runtime.data} error={runtime.error} onRetry={runtime.refresh} items={store.items} /><section className="card"><h2>Workspace preferences</h2><div className="settings-grid"><label>Color theme<select value={theme} onChange={event => setTheme(event.target.value)}><option value="dark">Dark</option><option value="light">Light</option></select></label><label><input type="checkbox" checked={polling} onChange={event => setPolling(event.target.checked)} /> Enable 30-second read polling</label></div><p className="muted">Polling pauses in hidden tabs and during incident mutations; mutations are never retried automatically. Theme is stored locally; no incident data or credentials are stored in browser storage.</p><p className="notice">Local operator workspace. Selected-incident SSE is enabled. Production authentication and deployment are not implemented.</p></section></>}
        <footer className="page-footer"><span>OpsPilot AI · Enterprise operations workspace</span><span>SIMULATED INFRASTRUCTURE · HUMAN APPROVAL REQUIRED</span></footer>
      </main>
    </div>
  </div>;
}
