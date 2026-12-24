import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import WorkflowPanel from './WorkflowPanel';
import { createIncident, decideRemediation, listIncidents, startWorkflow } from '../api/incidents';

vi.mock('../api/incidents', () => ({
  createIncident: vi.fn(), decideRemediation: vi.fn(), listIncidents: vi.fn(), startWorkflow: vi.fn(),
}));

const incident = {
  id: 'test-id', title: 'Simulated incident', status: 'created', attempts: 0, max_attempts: 3,
  plan_version: 0, tasks: [], plan: [], history: [], observation: { metrics: {}, logs: [] },
};
const pending = {
  ...incident, status: 'awaiting_approval', plan_version: 1,
  plan: [{ action: 'throttle_worker', description: 'Simulate throttle worker' }],
  history: [{ sequence: 1, agent: 'planning', status: 'completed', message: 'Review plan', timestamp: '2026-12-15T12:00:00Z', attempt: 0, plan_version: 1 }],
};

beforeEach(() => {
  vi.resetAllMocks();
  listIncidents.mockResolvedValue([]);
  createIncident.mockResolvedValue({ incident });
  startWorkflow.mockResolvedValue({ incident: pending });
});

async function start() {
  render(<WorkflowPanel />);
  await waitFor(() => expect(listIncidents).toHaveBeenCalled());
  await waitFor(() => expect(screen.getByRole('button', { name: 'Create simulated incident' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Create simulated incident' }));
  fireEvent.click(await screen.findByRole('button', { name: 'Start workflow' }));
  await screen.findByRole('button', { name: 'Approve simulation' });
}

describe('workflow controls', () => {
  it('renders provider labels, evidence, source citations, and episode memory', async () => {
    startWorkflow.mockResolvedValue({ incident: { ...pending, provider: 'gemini', mode: 'live_llm', model: 'gemini-3.5-flash-lite',
      diagnosis_evidence: ['Measured CPU at 98 percent'], diagnosis_sources: ['cpu-source'],
      sources: [{ id: 'cpu-source', title: 'CPU runbook', text: 'Reference evidence' }],
      memories: [{ id: 'episode:prior', actions: ['throttle_worker'], attempts: 1, reasoning_mode: 'deterministic_mock' }],
      plan_rationale: 'CPU metric supports throttling', plan_sources: ['cpu-source'],
    } });
    await start();
    expect(screen.getByText(/Provider: gemini · Mode: live_llm/)).toBeInTheDocument();
    expect(screen.getByText('Measured CPU at 98 percent')).toBeInTheDocument();
    expect(screen.getByText('CPU runbook')).toBeInTheDocument();
    expect(screen.getByText(/episode:prior/)).toBeInTheDocument();
    expect(screen.getByText(/Plan evidence: CPU metric supports throttling/)).toBeInTheDocument();
  });
  it('displays provider rate-limit errors without inventing mock results', async () => {
    decideRemediation.mockRejectedValue(new Error('gemini_rate_limited'));
    await start();
    fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
    expect(decideRemediation).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm approval' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('gemini_rate_limited');
    expect(screen.getByTestId('workflow-status')).toHaveTextContent('awaiting_approval');
  });
  it('creates, starts, displays agent status, and approves the current plan', async () => {
    decideRemediation.mockResolvedValue({ incident: { ...pending, status: 'resolved', attempts: 1, report: 'Resolved simulation' } });
    await start();
    expect(createIncident).toHaveBeenCalledWith({ title: 'Simulated incident', scenario: 'high_cpu', simulated_failures: 0, max_attempts: 3 });
    expect(screen.getByText('completed · plan 1')).toBeInTheDocument();
    expect(screen.getByText('Review plan')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
    expect(decideRemediation).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm approval' }));
    expect(await screen.findByText('Resolved simulation')).toBeInTheDocument();
    expect(decideRemediation).toHaveBeenCalledWith('test-id', true, 1);
    expect(screen.queryByRole('button', { name: 'Approve simulation' })).not.toBeInTheDocument();
  });

  it('rejects without claiming resolution', async () => {
    decideRemediation.mockResolvedValue({ incident: { ...pending, status: 'rejected', report: 'Rejected simulation' } });
    await start();
    fireEvent.click(screen.getByRole('button', { name: 'Reject remediation' }));
    expect(decideRemediation).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm rejection' }));
    expect(await screen.findByText('Rejected simulation')).toBeInTheDocument();
    expect(decideRemediation).toHaveBeenCalledWith('test-id', false, 1);
  });

  it('shows a revised plan requiring a fresh decision', async () => {
    decideRemediation.mockResolvedValue({ incident: { ...pending, plan_version: 2, attempts: 1, reflection: 'Try the fallback' } });
    await start();
    fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
    expect(decideRemediation).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm approval' }));
    expect(await screen.findByText('Remediation plan 2')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Approve simulation' })).toBeInTheDocument();
    expect(screen.getByTestId('workflow-status')).toHaveTextContent('awaiting_approval');
  });

  it('displays backend errors and refreshes authoritative state', async () => {
    decideRemediation.mockRejectedValue(new Error('Stale plan version'));
    await start();
    fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
    expect(decideRemediation).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm approval' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Stale plan version');
    listIncidents.mockResolvedValue([{ incident: { ...pending, status: 'resolved' } }]);
    fireEvent.click(screen.getByRole('button', { name: 'Refresh incidents' }));
    await waitFor(() => expect(screen.getByTestId('workflow-status')).toHaveTextContent('resolved'));
  });

  it('shows initial backend failure and can recover', async () => {
    listIncidents.mockRejectedValueOnce(new Error('offline'));
    render(<WorkflowPanel />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load workflows');
    fireEvent.click(screen.getByRole('button', { name: 'Refresh incidents' }));
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
  });
});
