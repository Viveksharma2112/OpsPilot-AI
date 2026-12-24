import { expect, it, vi } from 'vitest';
import { createIncident, decideRemediation, listIncidents, startWorkflow } from './incidents';

it('sends creation, start, and version-bound decisions to the backend', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ incident: { id: 'id' } }) }));
  await createIncident({ title: 'CPU example', scenario: 'high_cpu' });
  await startWorkflow('id');
  await decideRemediation('id', false, 2);
  expect(fetch.mock.calls[0][0]).toBe('/api/v1/incidents');
  expect(JSON.parse(fetch.mock.calls[0][1].body).scenario).toBe('high_cpu');
  expect(fetch.mock.calls[1][0]).toBe('/api/v1/incidents/id/start');
  expect(JSON.parse(fetch.mock.calls[2][1].body)).toEqual({ approved: false, plan_version: 2 });
  expect(fetch.mock.calls[2][1].method).toBe('POST');
});

it('surfaces backend conflict errors', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, json: async () => ({ detail: 'Stale plan' }) }));
  await expect(decideRemediation('id', true, 1)).rejects.toThrow('Stale plan');
});

it('does not automatically repeat an aborted mutation', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new DOMException('aborted', 'AbortError')));
  await expect(startWorkflow('id')).rejects.toThrow('Refresh incidents before retrying');
  expect(fetch).toHaveBeenCalledTimes(1);
});

it('retrieves incident lists', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => [] }));
  await expect(listIncidents()).resolves.toEqual([]);
});
