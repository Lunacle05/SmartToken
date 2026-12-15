/** Resolve a report from the message's own task data, never a stale session bookmark. */
export function reportIdForTask(data, preference='balanced') {
  if (!data || typeof data !== 'object') return null;
  const current = data.runs?.[preference];
  return typeof current?.reportId === 'string' && current.reportId
    ? current.reportId
    : (typeof data.reportId === 'string' && data.reportId ? data.reportId : null);
}
export function reportHref(id) {
  return typeof id === 'string' && id
    ? './report.html?id=' + encodeURIComponent(id) : null;
}
