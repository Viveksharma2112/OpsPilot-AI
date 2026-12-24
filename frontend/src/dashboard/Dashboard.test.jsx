import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import App, { pages } from '../App';
import { createIncident, decideRemediation, listIncidents } from '../api/incidents';
import { getRuntime, listKnowledge } from '../api/knowledge';
import { toolHistory } from '../api/tools';
import { Comparison, MetricCharts } from './DataViews';
import ApprovalControls from '../components/ApprovalControls';
import WorkflowGraph from './WorkflowGraph';

vi.mock('../api/incidents', () => ({ listIncidents: vi.fn(), createIncident: vi.fn(), startWorkflow: vi.fn(), decideRemediation: vi.fn() }));
vi.mock('../api/knowledge', () => ({ getRuntime: vi.fn(), listKnowledge: vi.fn(), seedKnowledge: vi.fn(), ingestKnowledge: vi.fn(), searchKnowledge: vi.fn(), deleteKnowledge: vi.fn() }));
vi.mock('../api/tools', () => ({ toolHistory: vi.fn(), discoverTools: vi.fn() }));
vi.mock('../api/health', () => ({ getHealth: vi.fn().mockResolvedValue({ status: 'ok', version: '0.5.0', mode: 'simulated', timestamp: '2026-12-18T10:00:00Z' }) }));

const pending = { id: 'incident-1', title: 'CPU saturation', scenario: 'high_cpu', provider: 'deterministic_mock', mode: 'deterministic_mock', model: 'rules', status: 'awaiting_approval', attempts: 0, max_attempts: 3, plan_version: 1, created_at: '2026-12-18T10:00:00Z', plan: [{ action: 'capture_snapshot', description: 'Snapshot' }, { action: 'throttle_worker', description: 'Throttle simulation' }], tasks: [], history: [{ sequence: 1, agent: 'planning', status: 'completed', timestamp: '2026-12-18T10:00:02Z', attempt: 0, plan_version: 1, message: 'Plan ready' }], observation: { metrics: { cpu_percent: 98 }, logs: [] }, diagnosis: 'CPU pressure', diagnosis_evidence: ['CPU 98%'], plan_sources: ['source-1'], sources: [], memories: [] };
const resolved = { ...pending, id: 'incident-2', title: 'Service recovered', scenario: 'service_downtime', provider: 'gemini', status: 'resolved', report: 'Verified simulated recovery', attempts: 1, observation: { metrics: { service_available: 1 }, logs: [] } };
beforeEach(() => {
  vi.clearAllMocks(); window.history.replaceState({}, '', '/'); localStorage.clear();
  listIncidents.mockResolvedValue([{ incident: pending }, { incident: resolved }]);
  getRuntime.mockResolvedValue({ provider: 'deterministic_mock', mode: 'deterministic_mock', model: 'rules', usage: { requests: 0, total_tokens: 0, unknown_usage_requests: 0 } });
  listKnowledge.mockResolvedValue([]); toolHistory.mockResolvedValue({ events: [], status: 'not_connected' });
});
async function ready() { render(<App />); await screen.findByRole('button', { name: 'CPU saturation' }); }
function navigate(name) { fireEvent.click(within(screen.getByRole('navigation', { name: 'Primary navigation' })).getByRole('link', { name: new RegExp(`^${name}`) })); }

it('renders nine navigable views and retains the current backend incident state', async () => {
  await ready();
  for (const [, title] of pages) { navigate(title); expect(screen.getByRole('heading', { level: 1, name: title })).toBeInTheDocument(); }
  navigate('Human Approval Center'); expect(screen.getByText('CPU saturation')).toBeInTheDocument();
  expect(listIncidents).toHaveBeenCalledTimes(1);
});
it('supports mobile navigation expansion, closing on selection and Escape', async () => {
  await ready(); const toggle = screen.getByRole('button', { name: 'Open navigation' });
  fireEvent.click(toggle); expect(toggle).toHaveAttribute('aria-expanded', 'true');
  navigate('Settings'); expect(toggle).toHaveAttribute('aria-expanded', 'false');
  fireEvent.click(toggle); fireEvent.keyDown(toggle, { key: 'Escape' }); expect(toggle).toHaveAttribute('aria-expanded', 'false');
});
it('defaults to dark mode and persists an optional light theme without persisting incident data', async () => {
  await ready(); expect(document.documentElement.dataset.theme).toBe('dark');
  fireEvent.click(screen.getByRole('button', { name: 'Switch to light mode' }));
  expect(document.documentElement.dataset.theme).toBe('light'); expect(localStorage.getItem('opspilot-theme')).toBe('light');
  expect(localStorage.length).toBe(1);
});
it('filters incident inventory by title, status, scenario and provider', async () => {
  await ready(); navigate('Incident Management');
  fireEvent.change(screen.getByLabelText('Search incidents'), { target: { value: 'CPU' } });
  expect(screen.queryByRole('button', { name: 'Service recovered' })).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Search incidents'), { target: { value: '' } });
  fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'resolved' } });
  expect(screen.queryByRole('button', { name: 'CPU saturation' })).not.toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Provider filter'), { target: { value: 'deterministic_mock' } });
  expect(screen.getByText('No incidents match these filters.')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('Provider filter'), { target: { value: '' } });
  fireEvent.change(screen.getByLabelText('Scenario filter'), { target: { value: 'high_cpu' } });
  expect(screen.getByText('No incidents match these filters.')).toBeInTheDocument();
  expect(screen.getByText(/Severity is not supplied/)).toBeInTheDocument();
});
it('opens a deep-linked incident with evidence and captured before metrics', async () => {
  window.history.replaceState({}, '', '/#/incidents/incident-1'); render(<App />);
  expect(await screen.findByText('CPU pressure')).toBeInTheDocument();
  expect(screen.getByText('Before / after simulator metrics')).toBeInTheDocument();
  expect(screen.queryByText(/Before values unavailable/)).not.toBeInTheDocument();
});
it('requires confirmation, permits cancellation and sends one version-bound approval', async () => {
  decideRemediation.mockResolvedValue({ incident: { ...pending, status: 'resolved', attempts: 1 } });
  await ready(); navigate('Human Approval Center');
  fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' })); expect(decideRemediation).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' })); expect(decideRemediation).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
  fireEvent.click(screen.getByRole('button', { name: 'Confirm approval' }));
  await screen.findByText('No remediation plans awaiting approval.');
  expect(decideRemediation).toHaveBeenCalledExactlyOnceWith('incident-1', true, 1);
});
it('blocks mutations after a stale decision until authoritative refresh succeeds', async () => {
  decideRemediation.mockRejectedValue(new Error('Stale plan version'));
  await ready(); navigate('Human Approval Center');
  fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
  fireEvent.click(screen.getByRole('button', { name: 'Confirm approval' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Stale plan version');
  expect(screen.getByRole('button', { name: 'Approve simulation' })).toBeDisabled();
  listIncidents.mockResolvedValue([{ incident: { ...pending, plan_version: 2 } }]);
  fireEvent.click(screen.getByRole('button', { name: 'Retry incidents' }));
  await waitFor(() => expect(screen.getByRole('button', { name: 'Approve simulation' })).toBeEnabled());
  fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
  expect(screen.getByRole('dialog')).toHaveTextContent('Plan 2'); expect(decideRemediation).toHaveBeenCalledTimes(1);
});
it('invalidates an open confirmation when polling reveals a revised plan', () => {
  const actFn = vi.fn(); const view = render(<ApprovalControls incident={pending} act={actFn} />);
  fireEvent.click(screen.getByRole('button', { name: 'Approve simulation' }));
  view.rerender(<ApprovalControls incident={{ ...pending, plan_version: 2 }} act={actFn} />);
  expect(screen.getByRole('button', { name: 'Confirm approval' })).toBeDisabled();
  expect(screen.getByRole('alert')).toHaveTextContent('plan changed'); expect(actFn).not.toHaveBeenCalled();
});
it('shows unavailable provider data rather than assuming mock or showing a key', async () => {
  getRuntime.mockRejectedValue(new Error('Provider unavailable'));
  render(<App />); navigate('Settings');
  expect(await screen.findByText(/Provider configuration unavailable or loading/)).toBeInTheDocument();
  expect(screen.queryByText(/Deterministic mock reasoning is configured/)).not.toBeInTheDocument();
  expect(screen.queryByLabelText(/API key/i)).not.toBeInTheDocument();
});
it('distinguishes failed incident loads from zero-valued analytics and retries reads', async () => {
  listIncidents.mockRejectedValueOnce(new Error('Backend offline'));
  render(<App />); expect(await screen.findByRole('alert')).toHaveTextContent('Backend offline');
  expect(screen.getAllByText('Data unavailable or loading')).toHaveLength(4);
  fireEvent.click(screen.getByRole('button', { name: 'Retry incidents' }));
  await screen.findByRole('button', { name: 'CPU saturation' });
});
it('does not fabricate an unavailable baseline or cross-incident metric series', () => {
  render(<><Comparison incident={resolved} /><MetricCharts items={[pending, resolved]} /></>);
  expect(screen.getByText(/Before values unavailable/)).toBeInTheDocument();
  expect(screen.getByRole('img', { name: /CPU utilization: CPU saturation 98%/ })).toBeInTheDocument();
  expect(screen.getByText('No memory utilization observations available.')).toBeInTheDocument();
});
it('visualizes eight agents and the separate approval checkpoint with recorded history', () => {
  render(<WorkflowGraph incident={pending} />);
  expect(screen.getByRole('button', { name: /planning completed/ })).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /execution waiting/ })).toBeInTheDocument();
  expect(screen.getByText('Human checkpoint')).toBeInTheDocument();
  expect(screen.getAllByRole('button')).toHaveLength(8);
  fireEvent.click(screen.getByRole('button', { name: /planning completed/ }));
  expect(screen.getByText('Plan ready')).toBeInTheDocument();
});
it('does not poll hidden tabs or retry mutations automatically', async () => {
  await ready(); vi.useFakeTimers();
  try {
    Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' });
    const reads = listIncidents.mock.calls.length;
    await act(async () => { await vi.advanceTimersByTimeAsync(60000); });
    expect(listIncidents).toHaveBeenCalledTimes(reads);
    expect(createIncident).not.toHaveBeenCalled(); expect(decideRemediation).not.toHaveBeenCalled();
  } finally { Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' }); vi.useRealTimers(); }
});
