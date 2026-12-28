async function request(path = '', options = {}) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 240000);
  try {
    const response = await fetch(`/api/v1/incidents${path}`, {
      ...options, signal: controller.signal,
      credentials: 'include', headers: { 'Content-Type': 'application/json' },
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(typeof data.detail === 'string' ? data.detail : 'Invalid incident request');
    }
    return data;
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('Request timed out. Refresh incidents before retrying an action.');
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

export const listIncidents = () => request();
export const createIncident = body => request('', { method: 'POST', body: JSON.stringify(body) });
export const startWorkflow = id => request(`/${id}/start`, { method: 'POST' });
export const decideRemediation = (id, approved, plan_version) => request(`/${id}/approval`, {
  method: 'POST', body: JSON.stringify({ approved, plan_version }),
});
