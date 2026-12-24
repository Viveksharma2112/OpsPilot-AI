import { useState } from 'react';
import { discoverTools, toolHistory } from '../api/tools';

export default function ToolPanel({ incidents = [] }) {
  const [registry, setRegistry] = useState(null);
  const [history, setHistory] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [category, setCategory] = useState('');
  const [query, setQuery] = useState('');
  const [incidentId, setIncidentId] = useState('');
  async function refresh() {
    setBusy(true); setError('');
    try { setRegistry(await discoverTools()); setHistory(await toolHistory(incidentId || undefined)); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }
  return <section className="card mb-8" aria-label="MCP tools">
    <div className="flex flex-wrap justify-between gap-3"><h2 className="text-lg">Tool Registry</h2>
      <button disabled={busy} onClick={refresh}>{busy ? 'Connecting…' : 'Discover tools / refresh audit'}</button></div>
    <p className="my-3 text-sm">Actual local MCP communication over stdio. All infrastructure operations are simulated.</p>
    <p className="text-xs">Connection: {error ? 'Unavailable; prior data may be stale' : history?.status ?? 'Not checked'} · Transport: stdio · Sessions close after each request.</p>
    <div className="filters"><label>Find tool<input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search tool names" /></label><label>Tool category<select value={category} onChange={event => setCategory(event.target.value)}><option value="">All categories</option><option value="read_only">Read-only</option><option value="simulated_remediation">Simulated remediation</option></select></label><label>Tool history incident<select value={incidentId} onChange={event => { setIncidentId(event.target.value); setHistory(null); }}><option value="">All incidents</option>{incidents.map(item => <option value={item.id} key={item.id}>{item.title} · {item.id.slice(0, 8)}</option>)}</select></label></div>
    <p className="muted small">Select an incident, then refresh audit. Discovery opens a bounded local stdio session; no model requests are made.</p>
    {error && <p role="alert" className="my-3 text-red-800">{error}</p>}
    {!registry && !busy && <p className="empty-state">Discover tools to load the actual registry.</p>}
    {registry && <ul className="my-3 grid gap-2 md:grid-cols-3">{registry.tools.filter(tool => (!category || tool.category === category) && tool.name.toLowerCase().includes(query.toLowerCase())).map(tool =>
      <li key={tool.name} className="rounded bg-slate-50 p-2 text-xs"><strong>{tool.name}</strong><br />{tool.category}
        <details><summary>Typed input schema</summary><pre className="max-h-40 overflow-auto">{JSON.stringify(tool.input_schema, null, 2)}</pre></details><details><summary>Typed output schema</summary><pre>{tool.output_schema ? JSON.stringify(tool.output_schema, null, 2) : 'Not provided'}</pre></details></li>)}</ul>}
    {registry && !registry.tools.some(tool => (!category || tool.category === category) && tool.name.toLowerCase().includes(query.toLowerCase())) && <p className="empty-state">No tools match these filters.</p>}
    <h3 className="mt-4 font-semibold">Tool Execution History</h3>
    <p className="text-xs text-slate-500">Sanitized, process-local audit. Refresh after a workflow or approval.</p>
    {history && <div className="mt-3 max-h-96 overflow-auto"><table className="w-full text-left text-xs"><thead><tr>
      {['Incident / agent', 'Tool', 'Arguments', 'Outcome', 'Duration', 'Approved plan'].map(label => <th className="p-2" key={label}>{label}</th>)}
    </tr></thead><tbody>{history.events.map((entry, index) => <tr key={`${entry.timestamp}-${index}`}>
      <td className="p-2">{entry.incident_id.slice(0, 8)} / {entry.agent}</td><td className="p-2">{entry.tool}</td>
      <td className="p-2">{JSON.stringify(entry.arguments)}</td><td className="p-2">{entry.status}{entry.error && `: ${entry.error}`}</td>
      <td className="p-2">{entry.duration_ms} ms</td><td className="p-2">{entry.approved_version ?? 'Not applicable'}</td>
    </tr>)}</tbody></table>{history.events.length === 0 && <p>No tool executions recorded.</p>}</div>}
  </section>;
}
