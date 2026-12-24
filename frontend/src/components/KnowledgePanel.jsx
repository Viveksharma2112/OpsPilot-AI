import { useEffect, useState } from 'react';
import { deleteKnowledge, getRuntime, ingestKnowledge, listKnowledge, searchKnowledge, seedKnowledge } from '../api/knowledge';

const scenarios = ['high_cpu', 'memory_exhaustion', 'service_downtime', 'disk_exhaustion', 'database_connections'];
const field = 'mt-1 w-full rounded border border-slate-300 bg-white p-2 text-sm';

export default function KnowledgePanel() {
  const [runtime, setRuntime] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [results, setResults] = useState([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [searched, setSearched] = useState(false);
  const [query, setQuery] = useState('CPU overload');
  const [scenario, setScenario] = useState('high_cpu');
  const [id, setId] = useState('custom-runbook');
  const [title, setTitle] = useState('Custom troubleshooting guide');
  const [content, setContent] = useState('');
  useEffect(() => {
    let active = true;
    Promise.all([getRuntime(), listKnowledge()]).then(([info, docs]) => {
      if (!Array.isArray(docs)) throw new Error('Unexpected document response');
      if (active) { setRuntime(info); setDocuments(docs); setLoaded(true); }
    }).catch(() => { if (active) setError('Knowledge or provider information unavailable.'); })
      .finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, []);
  async function action(operation) {
    setBusy(true); setError('');
    try { await operation(); const docs = await listKnowledge(); if (!Array.isArray(docs)) throw new Error('Unexpected document response'); setDocuments(docs); setLoaded(true); setRuntime(await getRuntime()); }
    catch (failure) { setError(failure.name === 'TimeoutError' ? 'Local embedding request timed out. Refresh before retrying.' : failure.message); }
    finally { setBusy(false); }
  }
  return <section className="card mb-6" aria-label="Knowledge and provider">
    <h2 className="text-lg">Reasoning provider & knowledge</h2>
    <p className="mt-2 text-sm" data-testid="provider-mode">{runtime ? `${runtime.provider} · ${runtime.mode} · ${runtime.model}` : 'Provider information pending'}</p>
    <p className="mt-1 text-xs text-slate-500">{!runtime ? 'Provider unavailable. No reasoning mode is assumed.' : runtime.mode === 'live_llm' ? 'Live Gemini reasoning; remediation is still simulated and requires approval.' : 'Offline deterministic mock reasoning. A configured key alone does not enable live calls.'}</p>
    <p className="mt-1 text-xs text-slate-500">Local embeddings: {runtime?.embedding_model ?? 'pending'} · Provider requests: {runtime?.usage?.requests ?? 'Unavailable'} · Tokens: {runtime?.usage?.total_tokens ?? 'Unavailable'}</p>
    {error && <p role="alert" className="my-3 text-sm text-red-700">{error}</p>}
    <div className="my-3 flex flex-wrap gap-2"><button disabled={busy} onClick={() => action(seedKnowledge)}>Load bundled runbooks</button><button disabled={busy} onClick={() => action(async () => {})}>Refresh knowledge</button></div>
    <p className="text-xs text-slate-500">First ingestion downloads a free local embedding model into this workspace. Documents are untrusted references. Never submit credentials.</p>
    {busy && <p aria-live="polite" className="mt-2 text-sm">Processing local knowledge…</p>}
    {!busy && loaded && !documents.length && <p className="empty-state">No semantic documents indexed. Load bundled runbooks or ingest a reference.</p>}
    <ul className="my-3 space-y-2">{documents.map(doc => <li key={doc.document_id} className="flex flex-wrap items-center justify-between gap-2 text-sm"><span>{doc.title} · {doc.scenario} · {doc.chunks} chunks</span><button disabled={busy} onClick={() => action(() => deleteKnowledge(doc.document_id))} aria-label={`Delete ${doc.title}`}>Delete</button></li>)}</ul>
    <details><summary className="cursor-pointer text-sm font-semibold">Search or ingest a runbook</summary>
      <label className="mt-3 block text-sm">Knowledge scenario<select className={field} value={scenario} onChange={event => setScenario(event.target.value)}>{scenarios.map(value => <option key={value}>{value}</option>)}</select></label>
      <form className="my-3" onSubmit={event => { event.preventDefault(); action(async () => { setResults(await searchKnowledge({ query, scenario })); setSearched(true); }); }}><label className="text-sm">Search knowledge<input className={field} value={query} minLength={3} maxLength={500} required onChange={event => setQuery(event.target.value)} /></label><button className="mt-2" disabled={busy}>Search references</button></form>
      {searched && !results.length && !busy && <p className="empty-state">No matching references. Try another query or scenario.</p>}
      {results.length > 0 && <p className="muted small">Untrusted reference previews. Cosine distance is not a probability or confidence score.</p>}
      <ul className="space-y-3">{results.map(source => <li key={source.id} className="rounded bg-slate-50 p-3 text-xs"><strong>{source.title}</strong><p className="break-all">{source.id} · distance {source.distance.toFixed(3)}</p><p className="mt-2 whitespace-pre-wrap">{source.text}</p></li>)}</ul>
      <form className="mt-4 space-y-2" onSubmit={event => { event.preventDefault(); action(() => ingestKnowledge({ document_id: id, title, scenario, content })); }}>
        <label className="block text-sm">Document ID<input className={field} pattern="[a-z0-9][a-z0-9_-]{2,59}" value={id} onChange={event => setId(event.target.value)} required /></label>
        <label className="block text-sm">Document title<input className={field} value={title} minLength={3} maxLength={120} onChange={event => setTitle(event.target.value)} required /></label>
        <label className="block text-sm">Runbook content<textarea className={field} rows={5} minLength={40} maxLength={20000} value={content} onChange={event => setContent(event.target.value)} required /></label>
        <button disabled={busy}>Ingest runbook</button>
      </form>
    </details>
  </section>;
}
