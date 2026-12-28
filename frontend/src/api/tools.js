async function request(path) {
  const response = await fetch(`/api/v1/tools${path}`, { credentials: 'include', signal: AbortSignal.timeout(45000) });
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail || 'MCP request failed');
  return body;
}
export const discoverTools = () => request('');
export const toolHistory = incidentId => request(`/history${incidentId ? `?incident_id=${encodeURIComponent(incidentId)}` : ''}`);
