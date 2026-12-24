import { useState } from 'react';
import { agents, label, nodeStatus } from './model';
import { Badge, Empty } from './DataViews';

const positions = [[3, 25], [36, 25], [69, 25], [69, 155], [36, 155], [36, 290], [69, 290], [69, 430]];
export default function WorkflowGraph({ incident, events = [] }) {
  const [selected, setSelected] = useState('supervisor');
  return <section className="card"><div className="section-heading"><div><p className="eyebrow">LANGGRAPH EXECUTION</p><h2>Eight agents. One governed workflow.</h2></div><span className="micro-tag">SNAPSHOT VIEW</span></div>
    <p className="muted">Node states reflect recorded history only. Synchronous requests do not expose per-node live progress. No hidden model reasoning is displayed.</p>
    {!incident ? <Empty>Select an incident to inspect its workflow.</Empty> : <>
      <div className="graph-scroll" tabIndex={0} aria-label="Workflow diagram, scroll horizontally on small screens"><div className="workflow-canvas">
        <svg viewBox="0 0 1000 530" role="img" aria-label="Supervisor to monitoring to knowledge retrieval to diagnosis to planning; approval gates execution; verification routes through supervisor to replanning or reporting. Rejection routes to reporting.">
          <defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0 0 L8 4 L0 8" fill="currentColor" /></marker></defs>
          <g fill="none" stroke="currentColor" strokeWidth="1.5" markerEnd="url(#arrow)"><path d="M285 60 H355 M615 60 H685 M815 95 V150 M690 190 H620 M360 190 H290 M155 225 V325 H350 M615 325 H685" />
            <path className="conditional-edge" d="M815 360 V395 H320 V12 H155 V25 M155 95 V125 H485 V155 M155 95 V500 H815 V495 M155 225 V465 H685" /></g>
          <g className="edge-label"><text x="180" y="117">replan</text><text x="170" y="310">approved</text><text x="330" y="387">verification → supervisor</text><text x="200" y="455">rejected → report</text><text x="330" y="517">resolved / exhausted → report</text></g>
        </svg>
        {agents.map((agent, index) => { const state = nodeStatus(incident, agent); return <button key={agent} className={`graph-node ${selected === agent ? 'selected' : ''}`} style={{ left: `${positions[index][0]}%`, top: positions[index][1] }} onClick={() => setSelected(agent)} aria-pressed={selected === agent} aria-label={`${label(agent)} ${state}`}>
          <span className="node-index">0{index + 1}</span><strong>{label(agent)}</strong><Badge value={state} /></button>; })}
        <div className="approval-node" style={{ left: '3%', top: 155 }}><strong>Human checkpoint</strong><Badge value={incident.status === 'awaiting_approval' ? 'waiting' : incident.status === 'rejected' ? 'rejected' : incident.history?.some(row => row.agent === 'approval') ? 'completed' : 'not observed'} /><small>Exact plan v{incident.plan_version}</small></div>
      </div></div>
      <div className="graph-legend">Completed · Running (only when reported) · Waiting · Failed · Skipped (no event in terminal snapshot) · Not observed</div>
      <div className="node-inspector"><h3>{label(selected)} agent</h3>
        {(incident.history ?? []).filter(row => row.agent === selected).map(row => <p key={row.sequence}><Badge value={row.status} /> Plan {row.plan_version} · attempt {row.attempt} · {new Date(row.timestamp).toLocaleString()}<span className="block">{row.message}</span></p>)}
        {!incident.history?.some(row => row.agent === selected) && <p className="muted">No event recorded for this node.</p>}
        <h3>Associated tool calls</h3>{events.filter(row => row.incident_id === incident.id && row.agent === selected).map((row, index) => <p key={index}><code>{row.tool}</code> · {row.status} · {row.duration_ms} ms · plan {row.arguments?.plan_version}</p>)}
        {!events.some(row => row.incident_id === incident.id && row.agent === selected) && <p className="muted">No matching tool calls in the loaded history.</p>}
      </div>
    </>}
  </section>;
}
