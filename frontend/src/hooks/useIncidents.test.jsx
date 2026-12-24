import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { useIncidents } from './useIncidents';

vi.mock('../api/incidents', () => ({ listIncidents: vi.fn(async () => []) }));

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

it('isolates incident cursors, deduplicates events, reconnects and closes subscriptions', async () => {
  const sources = [];
  class Source {
    constructor() { this.listeners = {}; this.close = vi.fn(); sources.push(this); }
    addEventListener(name, listener) { this.listeners[name] = listener; }
    removeEventListener(name) { delete this.listeners[name]; }
    emit(id, incident, name = 'workflow.updated') {
      this.listeners[name]({ lastEventId: id, data: JSON.stringify({ payload: { incident } }) });
    }
  }
  vi.stubGlobal('EventSource', Source);
  const { result, unmount } = renderHook(useIncidents);
  await waitFor(() => expect(result.current.busy).toBe(false));
  act(() => result.current.setSelectedId('a'));
  act(() => sources[0].emit('1', { id: 'a', status: 'awaiting_approval' }));
  act(() => sources[0].emit('1', { id: 'a', status: 'wrong_duplicate' }));
  expect(result.current.selected.status).toBe('awaiting_approval');
  act(() => sources[0].onerror());
  expect(result.current.streamStatus).toBe('reconnecting');
  act(() => result.current.setSelectedId('b'));
  expect(sources[0].close).toHaveBeenCalled();
  act(() => sources[1].emit('1', { id: 'b', status: 'resolved' }, 'recovery.snapshot'));
  expect(result.current.selected.status).toBe('resolved');
  act(() => sources[1].emit('2', { id: 'a', status: 'foreign' }));
  expect(result.current.selected.status).toBe('resolved');
  unmount();
  expect(sources[1].close).toHaveBeenCalled();
});

it('reopens a permanently closed stream after downtime and cancels retries on unmount', async () => {
  vi.useFakeTimers();
  const sources = [];
  class Source {
    constructor() { this.readyState = 2; this.close = vi.fn(); sources.push(this); }
    addEventListener() {}
    removeEventListener() {}
  }
  vi.stubGlobal('EventSource', Source);
  const { result, unmount } = renderHook(useIncidents);
  await act(async () => {});
  act(() => result.current.setSelectedId('a'));
  act(() => sources[0].onerror());
  expect(result.current.streamStatus).toBe('reconnecting');
  expect(sources[0].close).toHaveBeenCalled();
  await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
  expect(sources).toHaveLength(2);
  act(() => sources[1].onopen());
  expect(result.current.streamStatus).toBe('connected');
  act(() => sources[1].onerror());
  unmount();
  await vi.advanceTimersByTimeAsync(30000);
  expect(sources).toHaveLength(2);
});
