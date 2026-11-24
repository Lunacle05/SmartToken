/* Formal task analysis detail page — synchronized read-only planning results with UI preview selection. */
import { icon } from '../core/icons.js';
import { escapeHtml, getSearchParams, truncate, formatNumber } from '../core/utils.js';
import { routesPanelHtml } from '../core/formal-routes.js';
import { buildAnalysisReport } from '../services/smarttoken-report.js';
import {
  getActiveSession, getSession, setActiveSession, getWorkflow, updateWorkflow, upsertReport
} from '../core/store.js';
import { headerActions, showToast, renderSidebarHistory } from '../components/shell.js';

function latestIntegration(wf) {
  const entries = Object.entries(wf?.integrations || {});
  return entries.length ? entries[entries.length - 1][1] : null;
}

function runSummary(data) {
  if (!data?.view) return '<div class="pipeline-empty">尚未执行。返回对话工作台可发起课程模拟执行。</div>';
  const view = data.view;
  return `<div class="pipeline-run">
    <p class="pipeline-footnote">${view.mode==='course_mock'?'模拟执行':view.mode==='real_execution'?'真实执行':'执行状态'} · ${escapeHtml(view.status)} · ${escapeHtml(view.selected_plan||'未知')}</p>
    ${view.error ? `<p class="pipeline-note">错误码 ${escapeHtml(view.error.code)}</p>` : ''}
    <div class="pipeline-table-wrap"><table class="pipeline-table">
      <thead><tr><th>步骤</th><th>模型</th><th>状态</th><th>预计输入</th><th>预计输出</th><th>Actual</th><th>来源</th></tr></thead>
      <tbody>${view.steps.map(s => `<tr>
        <td class="mono">${escapeHtml(s.subtask_id)} [${escapeHtml(s.step_kind)}]</td>
        <td>${escapeHtml(s.model_id)}</td>
        <td>${escapeHtml(s.execution_status)}</td>
        <td class="mono">${formatNumber(s.input_tokens_est)}</td>
        <td class="mono">${formatNumber(s.output_tokens_est)}</td>
        <td class="mono">${s.actual_input_tokens === null ? '未知' : formatNumber(s.actual_input_tokens)} / ${s.actual_output_tokens === null ? '未知' : formatNumber(s.actual_output_tokens)}</td>
        <td>${escapeHtml(s.usage_source)}</td>
      </tr>`).join('')}</tbody>
    </table></div>
    <p class="pipeline-footnote">Provider Actual 费用：${typeof view.actual_total_cost_usd === 'number' ? '$' + view.actual_total_cost_usd.toFixed(8) : '未知（无完整回执）'} · 预计费用：${typeof view.estimated_total_cost_usd === 'number' ? '$' + view.estimated_total_cost_usd.toFixed(8) : '未知'}（预测值）</p>
  </div>`;
}

export function initPipelinePage() {
  const requestedId = getSearchParams().get('chat');
  if (requestedId && getSession(requestedId)) setActiveSession(requestedId);
  const session = getActiveSession();
  const root = document.getElementById('page-view');
  if (!session) {
    root.innerHTML = '<section class="pipeline-page"><div class="pipeline-container"><div class="card empty-report"><h2>没有可分析的会话</h2><p>请先在对话工作台输入任务并完成四人分析。</p><a class="btn btn-primary" href="./index.html">前往对话工作台</a></div></div></section>';
    return;
  }
  const wf = getWorkflow(session.id) || {};
  const data = latestIntegration(wf);
  const latestKey = Object.keys(wf.integrations||{}).at(-1);
  const preview = data?.preview;
  const preference=data?.selectedPreference||'balanced';
  const activeRun=data?.runs?.[preference]||null;
  const existingReportId=activeRun?.reportId||data?.reportId||null;
  headerActions(`
    <span class="badge">任务分析详情 · 与工作台同一数据</span>
    <a class="btn" href="./index.html?chat=${encodeURIComponent(session.id)}">${icon('chat',{size:'small'})} 返回会话</a>
  `);
  if (!preview) {
    root.innerHTML = `<section class="pipeline-page"><div class="pipeline-container">
      <div class="card empty-report">
        <h2>当前会话还没有正式分析记录</h2>
        <p>返回对话工作台输入任务并完成四人分析后，这里会展示同一任务的 DAG、路线与执行状态。本页面不再重复输入 Prompt、预算或偏好，也不加载历史演示数据。</p>
        <a class="btn btn-primary" href="./index.html?chat=${encodeURIComponent(session.id)}">返回对话工作台</a>
      </div>
      <details class="pipeline-advanced" style="margin-top:18px">
        <summary>研究与实验工具（非正式用户分析）</summary>
        <div class="research-links">
          <a class="btn" href="./recommendations.html">LLC 参考预测</a>
          </div>
        <p class="pipeline-footnote">旧的手动 JSON 导入、文件上传与历史模拟已归入上述研究工具，不属于正式任务分析。</p>
      </details>
    </div></section>`;
    renderSidebarHistory('pipeline');
    return;
  }
  const lastUser = [...session.messages].reverse().find(m => m.role === 'user');
  const prompt = data.request?.original_prompt || lastUser?.content || '';
  const top = preview.routes?.[0];
  root.innerHTML = `<section class="pipeline-page"><div class="pipeline-container">
    <div class="pipeline-hero">
      <div><div class="eyebrow">FORMAL TASK ANALYSIS</div>
        <h1>${escapeHtml(truncate(prompt || '任务分析', 40))}</h1>
        <p>与统一工作台关联的任务分析。</p></div>
      <div class="pipeline-badges"><span class="badge">${top?.plan_type === 'direct' ? 'Direct · 单步' : 'Split · ' + (top?.steps?.length ?? 0) + ' 步'}</span>
        <span class="badge">${escapeHtml([...new Set((top?.steps||[]).map(step=>step.model_id))].join(' / ')||'无可行模型分配')}</span></div>
    </div>
    ${routesPanelHtml(preview, { prompt, selectedPreference:preference,
      selectedTopology:data?.selectedTopology||'auto',selectionMode:data?.selectionMode||'strategy' })}
    <section class="pipeline-panel" style="margin-top:17px">
      <div class="pipeline-panel-head"><div><h2>执行状态</h2><p>与工作台执行记录一致；实际 Token 仅来自核验过的回执。</p></div></div>
      ${runSummary(activeRun)}
    </section>
    <div class="report-actions-row" style="margin-top:15px">
      ${existingReportId?`<a class="btn btn-primary" href="./report.html?id=${encodeURIComponent(existingReportId)}">查看本次任务的自动报告</a>`:
      '<a class="btn" href="./reports.html">查看运行记录（本会话尚无保存的报告）</a>'}
      <a class="btn" href="./index.html?chat=${encodeURIComponent(session.id)}">返回主工作台继续执行</a>
    </div>
    <details class="pipeline-advanced" style="margin-top:18px">
      <summary>研究与实验工具（非正式用户分析）</summary>
      <div class="research-links">
        <a class="btn" href="./recommendations.html">LLC 参考预测</a>
      </div>
    </details>
  </div></section>`;
  // Preview choices are persisted in the same conversation's integration.
  // No second /routes or /run request is triggered by these UI-only changes.
  const choose=(patch)=>{
    if(!latestKey||!data?.preview?.planning_only)return;
    const next={...data,...patch};
    updateWorkflow(session.id,{integrations:{...(wf.integrations||{}),[latestKey]:next}});
    if(data.reportId){
      upsertReport(buildAnalysisReport({session,request:data.request,preview:data.preview,
        selectedPreference:next.selectedPreference||'balanced',
        selectedTopology:next.selectedTopology||'auto',selectionMode:next.selectionMode||'strategy',
        reportId:data.reportId,createdAt:data.reportCreatedAt}));
    }
    initPipelinePage();
  };
  root.querySelectorAll('[data-select-preference]').forEach(button=>{
    button.addEventListener('click',()=>choose({selectedPreference:button.dataset.selectPreference,
      selectedTopology:'auto',selectionMode:'strategy'}));
  });
  root.querySelectorAll('[data-select-topology]').forEach(button=>{
    button.addEventListener('click',()=>{
      const kind=button.dataset.selectTopology;
      const pref=data?.selectedPreference||'balanced';
      const option=preview?.topology_comparison_by_preference?.[pref]?.structures?.[kind];
      if(option?.status==='feasible'&&option.route)
        choose({selectedTopology:kind,selectionMode:'structure'});
    });
  });
  root.querySelectorAll('.route-card-formal .route-head').forEach(head => {
    head.addEventListener('click', () => {
      const analysis = head.parentElement.querySelector('.route-analysis');
      if (analysis) { analysis.open = true; analysis.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }
    });
  });
  showToast(preview.status === 'ready' ? '已加载当前会话的正式分析记录' : '当前预览无可行路线');
  renderSidebarHistory('pipeline');
}
