import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import App from './App';
vi.mock('./components/KnowledgePanel', () => ({ default: () => null }));
vi.mock('./api/knowledge', () => ({ getRuntime: vi.fn().mockResolvedValue({ provider: 'deterministic_mock', mode: 'deterministic_mock' }) }));
vi.mock('./api/tools', () => ({ toolHistory: vi.fn().mockResolvedValue({ events: [] }) }));

// Isolate health requests from the workflow panel's independent initial list request.
vi.mock('./api/incidents', () => ({
  listIncidents: vi.fn().mockResolvedValue([]),
  createIncident: vi.fn(), startWorkflow: vi.fn(), decideRemediation: vi.fn(),
}));

const healthy = { status: 'ok', mode: 'simulated', version: '0.1.0', timestamp: '2026-12-15T12:00:00Z' };
const response = () => Promise.resolve({ ok: true, json: async () => healthy });

describe('backend connection', () => {
  it('shows loading and then live health', async () => {
    vi.stubGlobal('fetch', vi.fn(response));
    render(<App />);
    expect(screen.getByRole('status')).toHaveTextContent('Connecting');
    expect(await screen.findByText('Backend is healthy')).toBeInTheDocument();
    expect(fetch).toHaveBeenCalledWith('/api/v1/health', expect.objectContaining({ signal: expect.any(AbortSignal) }));
  });

  it('recovers from an unavailable backend on refresh', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValueOnce(new Error('offline')).mockImplementation(response));
    render(<App />);
    expect(await screen.findByText('Backend is unavailable')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Refresh status/ }));
    expect(await screen.findByText('Backend is healthy')).toBeInTheDocument();
  });

  it.each([
    { ok: false, status: 503 },
    { ok: true, json: async () => ({ status: 'unexpected' }) },
  ])('rejects unhealthy or malformed responses', async result => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(result));
    render(<App />);
    expect(await screen.findByText('Backend is unavailable')).toBeInTheDocument();
  });
});
