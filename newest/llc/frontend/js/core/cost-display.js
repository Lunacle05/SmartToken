/** User-facing cost displays. Never call a zero API rate 'zero total operating cost'. */
export function isUnpricedLocal(value) {
  return value?.cost_basis === 'local_compute_unpriced';
}
export function displayCost(value, basis) {
  const tag = typeof basis === 'string' ? basis : basis?.cost_basis;
  if (tag === 'local_compute_unpriced') return '未核算';
  return typeof value === 'number' && Number.isFinite(value) ? '$' + value.toFixed(8) : '—';
}
export function displayPerMillion(value) {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0
    ? '$' + value.toFixed(value >= 1 ? 2 : 4) : '—';
}
