/**
 * Internal icon helper: a small set of Lucide-like inline SVGs.
 * No CDN, icon font, or build step needed.
 */
const paths = {
  chat: '<path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5 8.2 8.2 0 0 1-3.7-.8L4 20l1.6-4.2a7.6 7.6 0 1 1 14.4-4.3Z"/>',
  report: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="10.7" cy="10.7" r="6.4"/><path d="m15.6 15.6 4.6 4.6"/>',
  arrow: '<path d="M5 12h14m-6-6 6 6-6 6"/>',
  arrowUp: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  arrowLeft: '<path d="M19 12H5m6-6-6 6 6 6"/>',
  chevron: '<path d="m9 18 6-6-6-6"/>',
  download: '<path d="M12 3v12m-4-4 4 4 4-4M5 17v3h14v-3"/>',
  file: '<path d="M13 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V10Z"/><path d="M13 3v7h7"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14-5L4 8m0-4v4h4M4 13a8 8 0 0 0 14 5l2-2m0 4v-4h-4"/>',
  close: '<path d="M5 5l14 14M19 5 5 19"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  chart: '<path d="M3 3v18h18M7 15l4-5 4 3 5-7"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  spark: '<path d="M12 3c.65 6.2 2.8 8.35 9 9-6.2.65-8.35 2.8-9 9-.65-6.2-2.8-8.35-9-9 6.2-.65 8.35-2.8 9-9Z"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  stop: '<rect x="7" y="7" width="10" height="10" rx="2"/>',
};
export function icon(name, { size = 'normal', label = '' } = {}) {
  const cls = size === 'small' ? 'icon icon-sm' : size === 'large' ? 'icon icon-lg' : 'icon';
  const aria = label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"';
  return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" ${aria}>${paths[name] || paths.file}</svg>`;
}
