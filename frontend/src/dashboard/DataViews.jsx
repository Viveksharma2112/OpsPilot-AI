import { useState } from 'react';
import { analytics, filterIncidents, label, scenarios } from './model';

export function Badge({ value }) { return <span className={`state state-${value}`}>{label(value)}</span>; }
export function Empty({ children }) { return <div className="empty-state"><span aria-hidden="true">◇</span><p>{children}</p></div>; }
export function SummaryCards({ items, available }) {
  const data = analytics(items);
  return <div className="stat-grid">{[['Total incidents', data.total, 'Current backend snapshot'], ['Resolved', data.resolved, 'Verified simulated recovery'], ['Failed / exhausted', data.failed, 'Terminal unsuccessful outcomes'], ['Pending', data.pending, `${data.approvals} awaiting approval`]].map(([name, value, help]) =>
    <article className="stat-card" key={name}><p>{name}</p><strong>{available ? value : '—'}</strong><small>{available ? help : 'Data unavailable or loading'}</small></article>)}</div>;
}

export function IncidentTable({ items, onOpen, compact = false, available = true }) {
  const [filters, setFilters] = useState({ query: '', status: '', scenario: '', provider: '', severity: '' });
  const change = key => event => setFilters(previous => ({ ...previous, [key]: event.target.value }));
  const filtered = filterIncidents(items, filters).sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''));
  return <section className="card"><div className="section-heading"><div><p className="eyebrow">INCIDENT QUEUE</p><h2>{compact ? 'Recent incidents' : 'Incident inventory'}</h2></div><span className="muted">{filtered.length} records</span></div>
    {!compact && <><div className="filters">
      <label className="search-field">Search incidents<input type="search" placeholder="Search title or incident ID" value={filters.query} onChange={change('query')} /></label>
      <label>Status<select value={filters.status} onChange={change('status')}><option value="">All statuses</option>{['created', 'running', 'awaiting_approval', 'resolved', 'failed', 'exhausted', 'rejected'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
      <label>Scenario filter<select value={filters.scenario} onChange={change('scenario')}><option value="">All scenarios</option>{scenarios.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
      <label>Provider filter<select value={filters.provider} onChange={change('provider')}><option value="">All providers</option>{[...new Set(items.map(item => item.provider).filter(Boolean))].map(value => <option key={value}>{value}</option>)}</select></label>
      <label>Severity<select value={filters.severity} onChange={change('severity')}><option value="">All severities</option><option value="unspecified">Not provided</option></select></label>
    </div><p className="muted small">Severity is not supplied by the current backend. No severity is inferred from a scenario.</p></>}
    {!available ? <Empty>Incident inventory unavailable or loading.</Empty> : filtered.length ? <div className="table-scroll" tabIndex={0} aria-label="Incident inventory table"><table><thead><tr><th>Incident</th><th>Status</th><th>Scenario</th><th>Provider</th>{!compact && <th>Severity</th>}<th>Plan</th></tr></thead><tbody>{(compact ? filtered.slice(0, 5) : filtered).map(item => <tr key={item.id}>
      <td><button className="text-button" onClick={() => onOpen(item.id)}>{item.title}</button><span className="cell-subtitle">{item.id.slice(0, 8)} · {item.created_at ? new Date(item.created_at).toLocaleString() : 'Time unavailable'}</span></td>
      <td><Badge value={item.status} /></td><td>{label(item.scenario)}</td><td>{item.provider ?? 'Unavailable'}</td>{!compact && <td className="muted">Not provided</td>}<td>v{item.plan_version}</td>
    </tr>)}</tbody></table></div> : <Empty>{items.length ? 'No incidents match these filters.' : 'No incidents yet. Create a simulated incident to begin.'}</Empty>}
  </section>;
}

const metricDefinitions = [['cpu_percent', 'CPU utilization', '%'], ['memory_percent', 'Memory utilization', '%'], ['disk_percent', 'Disk utilization', '%'], ['service_available', 'Service health', '']];
export function MetricCharts({ items }) {
  return <div className="metric-grid">{metricDefinitions.map(([key, title, unit]) => {
    const samples = items.filter(item => Number.isFinite(item.observation?.metrics?.[key])).slice(-6);
    return <section className="card metric-card" key={key}><div className="section-heading"><h2>{title}</h2><span className="micro-tag">SIMULATED</span></div><p className="muted small">Latest observed snapshot per incident · not a time-series</p>
      {samples.length ? <div className="bars" role="img" aria-label={`${title}: ${samples.map(item => `${item.title} ${item.observation.metrics[key]}${unit}`).join('; ')}`}>
        {samples.map(item => { const value = item.observation.metrics[key]; return <div className="bar-row" key={item.id}><div><span title={item.title}>{item.title}</span><strong>{key === 'service_available' ? (value === 1 ? 'Available' : 'Unavailable') : `${value}${unit}`}</strong></div><div className="bar-track"><span style={{ width: `${Math.max(0, Math.min(100, key === 'service_available' ? value * 100 : value))}%` }} /></div></div>; })}
      </div> : <Empty>No {title.toLowerCase()} observations available.</Empty>}
    </section>;
  })}</div>;
}

export function Comparison({ incident, baseline }) {
  const current = incident.observation?.metrics ?? {};
  return <section className="card"><h2>Before / after simulator metrics</h2><p className="muted small">Before: first pre-remediation snapshot observed in this browser session. After: latest backend snapshot; not historical telemetry.</p>
    {!baseline && <p className="notice">Before values unavailable — this browser did not observe the incident before remediation. Values are not reconstructed.</p>}
    {Object.keys(current).length ? <div className="table-scroll"><table><thead><tr><th>Metric</th><th>Before</th><th>Latest</th></tr></thead><tbody>{Object.entries(current).map(([key, value]) => <tr key={key}><td>{label(key)}</td><td>{baseline?.[key] ?? 'Unavailable'}</td><td>{value}</td></tr>)}</tbody></table></div> : <Empty>No simulator observations yet.</Empty>}
  </section>;
}

export function ToolActivity({ events, error, onRetry }) {
  return <section className="card"><div className="section-heading"><div><p className="eyebrow">MCP AUDIT</p><h2>Recent tool activity</h2></div>{onRetry && <button onClick={onRetry}>Refresh activity</button>}</div>
    {error && <p role="alert">{error} Cached events, if shown, may be stale.</p>}
    {events === null ? <Empty>Tool history unavailable or loading.</Empty> : events.length ? <ul className="activity-list">{events.slice(-8).reverse().map((row, index) => <li key={`${row.timestamp}-${index}`}><span className={`activity-dot ${row.status}`} /><div><strong>{row.tool}</strong><small>{row.agent} · {row.incident_id.slice(0, 8)} · {new Date(row.timestamp).toLocaleString()}</small></div><Badge value={row.status} /></li>)}</ul> : <Empty>No tool executions recorded in this backend process.</Empty>}
  </section>;
}

export function MemoryView({ items }) {
  const memories = [...new Map(items.flatMap(item => item.memories ?? []).map(memory => [memory.id, memory])).values()];
  return <section className="card"><p className="eyebrow">EPISODIC MEMORY</p><h2>Retrieved verified resolutions</h2><p className="muted">Separate from semantic runbook search. These are episodes referenced by loaded incidents, not a complete SQLite inventory.</p>
    {memories.length ? <ul className="memory-list">{memories.map(memory => <li key={memory.id}><strong>{label(memory.scenario)}</strong><code>{memory.id}</code><p>{memory.actions.join(' → ')} · {memory.attempts} attempts · {memory.reasoning_mode}</p><small>{memory.outcome ?? 'verified simulated resolution'}</small></li>)}</ul> : <Empty>No episodic memories retrieved by the loaded incidents.</Empty>}
  </section>;
}

export function Reports({ items, available, onOpen }) {
  const stats = analytics(items);
  return <><SummaryCards items={items} available={available} /><div className="two-column"><section className="card"><p className="eyebrow">OUTCOME QUALITY</p><h2>Resolution success rate</h2><strong className="big-number">{available && stats.success !== null ? `${stats.success.toFixed(1)}%` : 'Unavailable'}</strong><p className="muted">Resolved ÷ (resolved + failed + exhausted). Pending and rejected incidents excluded.</p><p>{stats.rejected} rejected incidents · current backend process only</p></section>
    <section className="card"><p className="eyebrow">ELAPSED TIME</p><h2>Average resolution time</h2><strong className="big-number">{available && stats.duration !== null ? `${stats.duration.toFixed(1)}s` : 'Unavailable'}</strong><p className="muted">Creation to final reporting event for {stats.durationSamples} resolved incidents with valid timestamps. Includes time awaiting human approval; not agent execution latency.</p></section></div>
    <section className="card"><h2>Final incident reports</h2>{items.some(item => item.report) ? items.filter(item => item.report).map(item => <article className="report-item" key={item.id}><button className="text-button" onClick={() => onOpen(item.id)}>{item.title}</button><Badge value={item.status} /><p>{item.report}</p><small>Sources: {item.report_sources?.join(', ') || 'None'}</small></article>) : <Empty>No final reports available.</Empty>}</section></>;
}

export function ProviderView({ runtime, error, onRetry, items }) {
  return <section className="card"><div className="section-heading"><div><p className="eyebrow">PROVIDER CONFIGURATION</p><h2>Reasoning & system</h2></div><button onClick={onRetry}>Refresh provider</button></div>
    {error && <p role="alert">{error} Any cached configuration below may be stale.</p>}
    {!runtime ? <Empty>Provider configuration unavailable or loading. No mode is assumed.</Empty> : <><dl className="settings-grid">{[['Persistence', runtime.persistence_backend], ['Workflow stream', runtime.workflow_stream], ['Provider', runtime.provider], ['Model', runtime.model], ['Reasoning mode', runtime.mode], ['Remediation', runtime.remediation], ['Local embeddings', runtime.embedding_model], ['Request budget', runtime.request_budget], ['Provider attempts', runtime.usage?.requests], ['Reported tokens', runtime.usage?.total_tokens], ['Unknown-usage requests', runtime.usage?.unknown_usage_requests]].map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value ?? 'Unavailable'}</dd></div>)}</dl><p className="notice">{runtime.mode === 'live_llm' ? 'Gemini live reasoning is configured. Remediation remains simulated and approval-gated.' : 'Deterministic mock reasoning is configured. No model requests are made in mock mode.'}</p></>}
    <p className="muted">Read-only configuration. Change provider settings on the backend; credentials are never displayed or editable here. Token totals exclude unreported usage. No silent provider fallback.</p>
    <h3>Reported incident errors</h3>{items.some(item => item.error) ? <ul>{items.filter(item => item.error).map(item => <li key={item.id}>{item.id.slice(0, 8)}: {item.error}</li>)}</ul> : <p className="muted">No errors reported by loaded incident snapshots.</p>}
  </section>;
}
