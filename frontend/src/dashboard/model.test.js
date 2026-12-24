import { expect, it } from 'vitest';
import { analytics, filterIncidents, nodeStatus } from './model';

it('calculates outcomes with explicit exclusions and observed resolution timestamps', () => {
  const start = '2026-12-18T10:00:00Z';
  const items = [{ status: 'resolved', created_at: start, history: [{ agent: 'reporting', timestamp: '2026-12-18T10:02:00Z' }] },
    { status: 'resolved' }, { status: 'failed' }, { status: 'exhausted' }, { status: 'rejected' }, { status: 'awaiting_approval' }];
  expect(analytics(items)).toMatchObject({ total: 6, resolved: 2, failed: 2, pending: 1, approvals: 1, rejected: 1, success: 50, duration: 120, durationSamples: 1 });
});
it('does not fabricate percentages or durations for empty and invalid data', () => {
  expect(analytics([])).toMatchObject({ success: null, duration: null });
  expect(analytics([{ status: 'resolved', created_at: 'bad', history: [] }]).duration).toBeNull();
});
it('combines search, status, scenario, provider and unspecified severity filters', () => {
  const items = [{ id: 'one', title: 'CPU incident', status: 'resolved', scenario: 'high_cpu', provider: 'gemini' },
    { id: 'two', title: 'CPU pending', status: 'awaiting_approval', scenario: 'high_cpu', provider: 'deterministic_mock' }];
  expect(filterIncidents(items, { query: 'CPU', status: 'resolved', scenario: 'high_cpu', provider: 'gemini', severity: 'unspecified' })).toEqual([items[0]]);
  expect(filterIncidents(items, { severity: 'critical' })).toEqual([]);
});
it('uses latest recorded node events and never invents running node progress', () => {
  const item = { status: 'awaiting_approval', history: [{ agent: 'verification', status: 'failed' }, { agent: 'planning', status: 'completed' }] };
  expect(nodeStatus(item, 'verification')).toBe('failed');
  expect(nodeStatus(item, 'planning')).toBe('completed');
  expect(nodeStatus(item, 'execution')).toBe('waiting');
  expect(nodeStatus({ status: 'running', next_agent: 'monitoring', history: [] }, 'monitoring')).toBe('not observed');
  expect(nodeStatus({ status: 'rejected', history: [] }, 'execution')).toBe('skipped');
  expect(nodeStatus({ status: 'running', history: [{ agent: 'monitoring', status: 'running' }] }, 'monitoring')).toBe('running');
});
