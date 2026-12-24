export async function getHealth(signal) {
  const response = await fetch('/api/v1/health', { signal });
  if (!response.ok) throw new Error(`API returned ${response.status}`);
  const data = await response.json();
  if (data.status !== 'ok' || data.mode !== 'simulated' || !data.version || !data.timestamp) {
    throw new Error('Unexpected health response');
  }
  return data;
}
