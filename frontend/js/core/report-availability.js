import {escapeHtml} from './utils.js';

export function reportDisplayVersion(report) {
  return [report.updatedAt,report.report_summary?'summary':'full',report.request?.status].join('|');
}

/** Incomplete snapshots must never masquerade as an empty completed report. */
export function reportAvailabilityHtml(report) {
  if(!['analysis_preview','smarttoken_run'].includes(report?.type))return '';
  if(report.report_summary)return '<section class="reports-page"><div class="reports-container"><section class="report-section" role="status"><h2>正在读取报告详情…</h2></section></div></section>';
  if(report.selection?.planned_route?.steps?.length||report.run?.steps?.length)return '';
  const status=report.request?.status;
  const failed=['failed','cancelled','preview_changed'].includes(status);
  const title=failed?'任务未完成':'任务尚未生成结果';
  const detail=report.error||report.run?.error||(status==='analyzing'?
    '分析完成后，这里会自动显示结果。如果原任务已中断，请返回任务重新分析。':'当前记录没有可显示的路线，请返回任务完成分析。');
  return `<section class="reports-page"><div class="reports-container"><a class="btn btn-quiet" href="./reports.html">全部记录</a>
    <h1>${title}</h1><p data-i18n-skip>${escapeHtml(report.task_prompt||'')}</p>
    <p role="status">${escapeHtml(typeof detail==='string'?detail:detail.message||title)}</p>
    <a class="btn btn-primary" href="./index.html?chat=${encodeURIComponent(report.sessionId||'')}">返回当前任务</a></div></section>`;
}
