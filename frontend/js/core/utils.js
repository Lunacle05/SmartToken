export function makeId(prefix = 'id') {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) return `${prefix}-${crypto.randomUUID()}`;
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}
export function formatDate(iso, includeTime = true) {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    ...(includeTime ? { hour: '2-digit', minute: '2-digit', hour12: false } : {})
  }).format(d);
}
export function truncate(text, limit = 44) {
  const t = String(text || '').replace(/\s+/g, ' ').trim();
  return t.length > limit ? t.slice(0, limit).trimEnd() + '…' : t;
}
export function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[ch]));
}
export function metricPercent(report) {
  const base = report?.metrics?.baselineTokens;
  const opt = report?.metrics?.optimizedTokens;
  if (typeof base !== 'number' || !Number.isFinite(base) || base <= 0 ||
      typeof opt !== 'number' || !Number.isFinite(opt) || opt < 0) return null;
  return Math.round((1 - opt / base) * 1000) / 10;
}
export function formatNumber(value) {
  return (typeof value === 'number' && Number.isFinite(value))
    ? new Intl.NumberFormat('en-US').format(value)
    : '—';
}
export function getSearchParams() { return new URLSearchParams(window.location.search); }
export function scenarioFromText(text) {
  if (/客服|售后|机器人/.test(text)) return '客服与售后';
  if (/销售|线索|获客/.test(text)) return '销售与转化';
  if (/知识库|检索|RAG|文档/.test(text)) return '知识库与检索';
  if (/代码|编程|开发/.test(text)) return '开发辅助';
  return '通用对话';
}
export function makeReportFilename(report, extension) {
  const name = String(report?.task_prompt?.trim() || report?.title || 'Optimization').replace(/[^a-zA-Z0-9\u4e00-\u9fa5]+/g, '-').slice(0, 30);
  return `SmartToken-${name || 'Report'}-${String(report?.id || 'report').slice(-6)}.${extension}`;
}
