import { useState } from 'react';
import { createIncident, startWorkflow } from '../api/incidents';
import { useIncidents } from '../hooks/useIncidents';
import ApprovalControls from './ApprovalControls';

const scenarios = [
  ['high_cpu', 'High CPU usage'], ['memory_exhaustion', 'Memory exhaustion'],
  ['service_downtime', 'Service downtime'], ['disk_exhaustion', 'Disk exhaustion'],
  ['database_connections', 'Database connection failures'],
];
const agents = ['supervisor', 'monitoring', 'knowledge_retrieval', 'diagnosis', 'planning', 'execution', 'verification', 'reporting'];
const inputClass = 'mt-1 w-full rounded-lg border border-slate-300 bg-white p-2 text-sm';

export default function WorkflowPanel() {
  const store = useIncidents();
  return <WorkflowContent store={store} />;
}

export function WorkflowContent({ store, showCreate = true, showSelect = true, persistence }) {
  const { items, selected, setSelected, busy, error, act, refresh, needsRefresh } = store;
  const [title, setTitle] = useState('Simulated incident');
  const [scenario, setScenario] = useState('high_cpu');
  const [failures, setFailures] = useState(0);
  const [maxAttempts, setMaxAttempts] = useState(3);

  return <section className="card mb-8" aria-label="Incident workflows">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><h2 className="text-lg">Incident workflows</h2><p className="mt-1 text-sm text-slate-500">Backend orchestration · Provider and reasoning mode recorded per incident</p></div>
      <button disabled={busy} onClick={refresh}>Refresh incidents</button>
    </div>
    <p className="my-3 text-xs text-amber-800">Simulation only. All actions change in-memory sample metrics. {persistence === 'postgresql' ? 'Incidents and pending approvals use durable PostgreSQL checkpoints.' : persistence === 'memory' ? 'Memory mode: incidents and approvals are lost on backend restart.' : 'Persistence mode is not yet available; check Settings before relying on restart recovery.'}</p>
    {showCreate && <form onSubmit={event => { event.preventDefault(); act(() => createIncident({ title, scenario, simulated_failures: failures, max_attempts: maxAttempts })); }}>
      <fieldset disabled={busy || needsRefresh} className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <label className="text-sm">Incident title<input className={inputClass} required minLength={3} maxLength={120} value={title} onChange={event => setTitle(event.target.value)} /></label>
        <label className="text-sm">Scenario<select className={inputClass} value={scenario} onChange={event => setScenario(event.target.value)}>{scenarios.map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label>
        <label className="text-sm">Simulated failed attempts<select className={inputClass} value={failures} onChange={event => setFailures(Number(event.target.value))}>{[0, 1, 2, 3].map(value => <option key={value}>{value}</option>)}</select></label>
        <label className="text-sm">Attempt limit<select className={inputClass} value={maxAttempts} onChange={event => setMaxAttempts(Number(event.target.value))}>{[1, 2, 3].map(value => <option key={value}>{value}</option>)}</select></label>
        <button type="submit" className="md:col-span-2 xl:col-span-4">Create simulated incident</button>
      </fieldset>
    </form>}
    {error && <p role="alert" className="mt-4 rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
    {busy && <p aria-live="polite" className="mt-3 text-sm">Processing backend request…</p>}
    {showSelect && <label className="mt-5 block text-sm">Select incident<select className={inputClass} disabled={busy} value={selected?.id ?? ''} onChange={event => setSelected(items.find(item => item.id === event.target.value) ?? null)}><option value="">Choose an incident</option>{items.map(item => <option key={item.id} value={item.id}>{item.title} · {item.status} · {item.id.slice(0, 8)}</option>)}</select></label>}
    {selected && <div className="mt-5 space-y-4">
      <div className="flex flex-wrap items-center gap-3"><h3 className="font-semibold">{selected.title}</h3><span data-testid="workflow-status" className="badge">{selected.status}</span><span className="text-sm text-slate-500">Attempt {selected.attempts}/{selected.max_attempts} · Plan {selected.plan_version}</span></div>
      <p className="break-all text-xs text-slate-400">{selected.id}</p>
      <p className="text-sm">Provider: {selected.provider ?? 'deterministic_mock'} · Mode: {selected.mode ?? 'deterministic_mock'} · Model: {selected.model ?? 'deterministic-rules-v1'}</p>
      <p className="text-xs text-slate-500">LLM requests: {selected.token_usage?.requests ?? 0} · Tokens: {selected.token_usage?.total_tokens ?? 0} · Requests without usage data: {selected.token_usage?.unknown_usage_requests ?? 0}</p>
      {selected.status === 'created' && <button disabled={busy || needsRefresh} onClick={() => act(() => startWorkflow(selected.id))}>Start workflow</button>}
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4" aria-label="Agent execution status">
        {agents.map(agent => {
          const last = selected.history.filter(entry => entry.agent === agent).at(-1);
          return <div key={agent} className="rounded-lg bg-slate-50 p-3"><p className="text-sm capitalize">{agent} Agent</p><p className="mt-1 text-xs text-slate-500">{last ? `${last.status} · plan ${last.plan_version}` : 'Not yet run'}</p></div>;
        })}
      </div>
      {selected.diagnosis && <p className="text-sm">{selected.diagnosis}</p>}
      {selected.diagnosis_evidence?.length > 0 && <div><h3 className="text-sm font-semibold">Diagnosis evidence</h3><ul className="list-inside list-disc text-sm">{selected.diagnosis_evidence.map((evidence, index) => <li key={index}>{evidence}</li>)}</ul><p className="break-all text-xs">Citations: {selected.diagnosis_sources?.join(', ') || 'None'}</p></div>}
      {selected.sources?.length > 0 && <details><summary className="text-sm font-semibold">Retrieved knowledge sources (untrusted references)</summary><ul className="space-y-2">{selected.sources.map(source => <li key={source.id} className="rounded bg-slate-50 p-3 text-xs"><strong>{source.title}</strong><p className="break-all">{source.id}</p><p className="whitespace-pre-wrap">{source.text}</p></li>)}</ul></details>}
      {selected.memories?.length > 0 && <div><h3 className="text-sm font-semibold">Relevant verified simulation memories</h3><ul className="text-xs">{selected.memories.map(memory => <li className="mt-2 break-all" key={memory.id}>{memory.id} · {memory.actions.join(', ')} · {memory.attempts} attempts · {memory.reasoning_mode}</li>)}</ul></div>}
      {selected.plan_rationale && <p className="text-sm">Plan evidence: {selected.plan_rationale}<span className="mt-1 block break-all text-xs">Sources: {selected.plan_sources?.join(', ') || 'None'}</span></p>}
      {selected.tasks.length > 0 && <p className="text-xs text-slate-500">Task decomposition: {selected.tasks.join(' → ')}</p>}
      {selected.plan.length > 0 && <div><h3 className="text-sm font-semibold">Remediation plan {selected.plan_version}</h3><ol className="ml-5 mt-2 list-decimal text-sm">{selected.plan.map(task => <li key={task.action}>{task.description}</li>)}</ol></div>}
      <ApprovalControls incident={selected} busy={busy} blocked={needsRefresh} act={act} />
      {selected.reflection && <p className="rounded-lg bg-blue-50 p-3 text-sm">Reflection: {selected.reflection}</p>}
      {selected.report && <p className="rounded-lg bg-slate-100 p-3 text-sm">{selected.report}</p>}
      {selected.report_sources?.length > 0 && <p className="break-all text-xs">Report citations: {selected.report_sources.join(', ')}</p>}
      {selected.memory_saved && <p className="text-xs text-emerald-700">Verified simulation facts saved to durable episode memory.</p>}
      {selected.memory_warning && <p className="text-xs text-amber-800">{selected.memory_warning}</p>}
      {selected.error && <p className="text-sm text-red-700">{selected.error}</p>}
      <details><summary className="cursor-pointer text-sm font-semibold">Simulated metrics and logs</summary><pre className="mt-2 overflow-auto rounded bg-slate-50 p-3 text-xs">{JSON.stringify(selected.observation, null, 2)}</pre></details>
      <div><h3 className="text-sm font-semibold">Agent execution history</h3><p className="mt-1 text-xs text-slate-500">Updated through selected-incident SSE, request responses and manual refresh.</p><ol className="mt-3 space-y-2">{selected.history.map(entry => <li key={entry.sequence} className="border-l-2 border-emerald-200 pl-3 text-xs"><span className="font-semibold capitalize">{entry.sequence}. {entry.agent} · {entry.status}</span><span className="ml-2 text-slate-400">{new Date(entry.timestamp).toLocaleTimeString()} · attempt {entry.attempt} · plan {entry.plan_version}</span><p className="mt-1 text-slate-600">{entry.message}</p></li>)}</ol></div>
    </div>}
  </section>;
}
