export function openIncidentEventStream(incidentId) {
  return new EventSource(`/api/v1/incidents/${encodeURIComponent(incidentId)}/events`);
}
