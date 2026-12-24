import { useEffect, useRef, useState } from 'react';
import { decideRemediation } from '../api/incidents';

export default function ApprovalControls({ incident, busy, blocked, act }) {
  const [decision, setDecision] = useState(null);
  const dialog = useRef(null);
  useEffect(() => {
    if (decision === null) return;
    const previous = document.activeElement;
    dialog.current?.focus();
    return () => previous?.focus();
  }, [decision]);
  if (incident.status !== 'awaiting_approval') return null;
  const stale = decision && (decision.id !== incident.id || decision.version !== incident.plan_version);
  return <div className="approval-card">
    <p>Human approval required for plan {incident.plan_version}. Review the proposed simulation before continuing.</p>
    <div className="button-row"><button disabled={busy || blocked} className="primary" onClick={() => setDecision({ id: incident.id, version: incident.plan_version, approved: true })}>Approve simulation</button>
      <button disabled={busy || blocked} onClick={() => setDecision({ id: incident.id, version: incident.plan_version, approved: false })}>Reject remediation</button></div>
    {decision && <div className="modal-backdrop"><section role="dialog" aria-modal="true" aria-labelledby="approval-heading" className="confirmation" tabIndex={-1} ref={dialog}
      onKeyDown={event => {
        if (event.key === 'Escape' && !busy) setDecision(null);
        if (event.key === 'Tab') {
          const buttons = [...dialog.current.querySelectorAll('button:not(:disabled)')];
          const next = event.shiftKey ? buttons[0] : buttons.at(-1);
          if (document.activeElement === next || document.activeElement === dialog.current) {
            event.preventDefault(); (event.shiftKey ? buttons.at(-1) : buttons[0])?.focus();
          }
        }
      }}>
      <p className="eyebrow">VERSION-BOUND DECISION</p><h2 id="approval-heading">Confirm {decision.approved ? 'approval' : 'rejection'}</h2>
      <p>{incident.title} · Plan {decision.version}</p>
      <ul>{incident.plan.map(step => <li key={step.action}><code>{step.action}</code> — {step.description}</li>)}</ul>
      <p>Simulation only. This submits one decision for this exact plan; it will not approve a revised plan.</p>
      {stale && <p role="alert">The plan changed. Cancel and review the latest version.</p>}
      <div className="button-row"><button disabled={busy} onClick={() => setDecision(null)}>Cancel</button>
        <button autoFocus className="primary" disabled={busy || blocked || stale} onClick={async () => {
          const current = decision; setDecision(null);
          await act(() => decideRemediation(current.id, current.approved, current.version));
        }}>Confirm {decision.approved ? 'approval' : 'rejection'}</button></div>
    </section></div>}
  </div>;
}
