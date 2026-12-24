import { useCallback, useEffect, useRef, useState } from 'react';

// Read-only polling: serialized per resource, paused while hidden or disabled.
export function useSnapshot(loader, validate, enabled = true) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const active = useRef(true);
  const locked = useRef(false);
  const refresh = useCallback(async () => {
    if (locked.current) return;
    locked.current = true; setBusy(true);
    try {
      const next = await loader();
      if (!validate(next)) throw new Error('Unexpected response');
      if (active.current) { setData(next); setError(''); }
    } catch (failure) { if (active.current) setError(failure.message); }
    finally { locked.current = false; if (active.current) setBusy(false); }
  }, [loader, validate]);
  useEffect(() => { active.current = true; refresh(); return () => { active.current = false; }; }, [refresh]);
  useEffect(() => {
    if (!enabled) return;
    const timer = setInterval(() => { if (document.visibilityState !== 'hidden') refresh(); }, 30000);
    return () => clearInterval(timer);
  }, [enabled, refresh]);
  return { data, error, busy, refresh };
}
