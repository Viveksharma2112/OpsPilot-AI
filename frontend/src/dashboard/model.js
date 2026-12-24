export const scenarios = ['high_cpu', 'memory_exhaustion', 'service_downtime', 'disk_exhaustion', 'database_connections'];
export const agents = ['supervisor', 'monitoring', 'knowledge_retrieval', 'diagnosis', 'planning', 'execution', 'verification', 'reporting'];
export const terminal = ['resolved', 'failed', 'exhausted', 'rejected'];
export const label = value => String(value ?? 'Unavailable').replaceAll('_', ' ');
export function analytics(items) {
  const resolved = items.filter(item => item.status === 'resolved');
  const failed = items.filter(item => ['failed', 'exhausted'].includes(item.status)).length;
  const durations = resolved.map(item => {
    const end = item.history?.filter(event => event.agent === 'reporting').at(-1)?.timestamp;
    return end && item.created_at ? (Date.parse(end) - Date.parse(item.created_at)) / 1000 : NaN;
  }).filter(value => Number.isFinite(value) && value >= 0);
  return { total: items.length, resolved: resolved.length, failed,
    pending: items.filter(item => !terminal.includes(item.status)).length,
    approvals: items.filter(item => item.status === 'awaiting_approval').length,
    rejected: items.filter(item => item.status === 'rejected').length,
    success: resolved.length + failed ? 100 * resolved.length / (resolved.length + failed) : null,
    duration: durations.length ? durations.reduce((sum, value) => sum + value, 0) / durations.length : null,
    durationSamples: durations.length };
}
export function filterIncidents(items, filters) {
  return items.filter(item => (!filters.query || `${item.title} ${item.id}`.toLowerCase().includes(filters.query.toLowerCase())) &&
    (!filters.status || item.status === filters.status) && (!filters.scenario || item.scenario === filters.scenario) &&
    (!filters.provider || item.provider === filters.provider) && (!filters.severity || (item.severity ?? 'unspecified') === filters.severity));
}
export function nodeStatus(item, agent) {
  if (!item) return 'not observed';
  const event = item.history?.filter(row => row.agent === agent).at(-1);
  if (event) return ['failed', 'running', 'waiting'].includes(event.status) ? event.status : 'completed';
  if (terminal.includes(item.status)) return 'skipped';
  return item.status === 'awaiting_approval' ? 'waiting' : 'not observed';
}
