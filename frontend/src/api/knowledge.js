async function request(path, options = {}) {
  const response = await fetch(`/api/v1/${path}`, {
    ...options, signal: AbortSignal.timeout(240000),
    credentials: 'include', headers: { 'Content-Type': 'application/json' },
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Knowledge request failed');
  return result;
}
export const getRuntime = () => request('runtime');
export const listKnowledge = () => request('knowledge');
export const seedKnowledge = () => request('knowledge/seed', { method: 'POST' });
export const ingestKnowledge = body => request('knowledge', { method: 'POST', body: JSON.stringify(body) });
export const searchKnowledge = body => request('knowledge/search', { method: 'POST', body: JSON.stringify(body) });
export const deleteKnowledge = id => request(`knowledge/${encodeURIComponent(id)}`, { method: 'DELETE' });
