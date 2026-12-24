import { useCallback, useEffect, useRef, useState } from 'react';
import { listIncidents } from '../api/incidents';
import { openIncidentEventStream } from '../api/events';

// One authoritative snapshot store for all dashboard pages; never replay mutations.
export function useIncidents() {
  const [items, setItems] = useState([]);
  const [selectedId, setSelectedId] = useState('');
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [available, setAvailable] = useState(false);
  const [needsRefresh, setNeedsRefresh] = useState(false);
  const [updated, setUpdated] = useState(null);
  const [baselines, setBaselines] = useState({});
  const [streamStatus, setStreamStatus] = useState('idle');
  const seenEvents = useRef(new Set());
  const locked = useRef(false);
  const mounted = useRef(true);
  const capture = useCallback(next => {
    setBaselines(previous => {
      const result = { ...previous };
      for (const item of next) if (item.attempts === 0 && Object.keys(item.observation?.metrics ?? {}).length && !result[item.id]) {
        result[item.id] = { ...item.observation.metrics };
      }
      return result;
    });
  }, []);
  const refresh = useCallback(async () => {
    if (locked.current) return;
    locked.current = true; setBusy(true);
    try {
      const data = await listIncidents();
      if (!Array.isArray(data) || data.some(row => !row.incident?.id)) throw new Error('Unexpected incident response');
      if (!mounted.current) return;
      const next = data.map(row => row.incident);
      setItems(next); capture(next); setAvailable(true); setError(''); setNeedsRefresh(false); setUpdated(new Date());
    } catch (failure) {
      if (mounted.current) setError(`Could not load workflows. ${failure.message}. Refresh incidents to retry.`);
    } finally { locked.current = false; if (mounted.current) setBusy(false); }
  }, [capture]);
  useEffect(() => { mounted.current = true; refresh(); return () => { mounted.current = false; }; }, [refresh]);
  useEffect(() => {
    if (!selectedId) { setStreamStatus('idle'); return undefined; }
    if (typeof EventSource === 'undefined') { setStreamStatus('unavailable'); return undefined; }
    let source;
    let retryTimer;
    let disposed = false;
    let retryDelay = 3000;
    seenEvents.current.clear();
    const eventNames = ['incident.created', 'workflow.updated', 'workflow.completed', 'recovery.snapshot'];
    const handle = event => {
      try {
        const message = JSON.parse(event.data);
        const incident = message.payload?.incident;
        if (incident?.id === selectedId && mounted.current && !disposed) {
          const key = `${selectedId}:${event.lastEventId}`;
          if (seenEvents.current.has(key)) return;
          seenEvents.current.add(key);
          if (seenEvents.current.size > 2400) seenEvents.current.delete(seenEvents.current.values().next().value);
          setItems(previous => [...previous.filter(item => item.id !== incident.id), incident]);
          setUpdated(new Date()); setAvailable(true); setStreamStatus('connected');
        }
      } catch { if (mounted.current) setStreamStatus('error'); }
    };
    const close = active => {
      eventNames.forEach(name => active.removeEventListener(name, handle));
      active.onopen = active.onerror = null;
      active.close();
    };
    const connect = () => {
      if (disposed) return;
      const active = openIncidentEventStream(selectedId);
      source = active;
      active.onopen = () => {
        if (!disposed && mounted.current) { retryDelay = 3000; setStreamStatus('connected'); }
      };
      active.onerror = () => {
        if (disposed || !mounted.current) return;
        setStreamStatus('reconnecting');
        // Native EventSource stops retrying after HTTP 500 during server downtime.
        // Re-open only this read stream; a new source receives an authoritative snapshot.
        if (active.readyState === 2) {
          close(active);
          clearTimeout(retryTimer);
          retryTimer = setTimeout(connect, retryDelay);
          retryDelay = Math.min(retryDelay * 2, 30000);
        }
      };
      eventNames.forEach(name => active.addEventListener(name, handle));
    };
    setStreamStatus('connecting');
    connect();
    return () => { disposed = true; clearTimeout(retryTimer); if (source) close(source); };
  }, [selectedId]);
  async function act(operation) {
    if (locked.current || needsRefresh) return;
    locked.current = true; setBusy(true); setError('');
    try {
      const { incident } = await operation();
      if (!incident?.id) throw new Error('Unexpected incident response');
      if (!mounted.current) return;
      setItems(previous => [...previous.filter(item => item.id !== incident.id), incident]);
      setSelectedId(incident.id); capture([incident]); setAvailable(true); setUpdated(new Date());
      return incident;
    } catch (failure) {
      if (mounted.current) { setNeedsRefresh(true); setError(`${failure.message}. Refresh incidents to check the latest state before retrying.`); }
    } finally { locked.current = false; if (mounted.current) setBusy(false); }
  }
  return { items, selected: items.find(item => item.id === selectedId) ?? null, selectedId,
    setSelected: item => setSelectedId(item?.id ?? ''), setSelectedId, busy, error, available,
    needsRefresh, updated, baselines, refresh, act, streamStatus };
}
