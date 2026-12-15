/* SmartToken conversation workbench — formal four-team integration flow.
 * input task -> four-team planning -> DAG & cost/quality comparison -> report */
import { icon } from '../core/icons.js';
import { getSearchParams, makeId } from '../core/utils.js';
import { safeInlineMarkdown } from '../core/markdown.js';
import { escapeHtml } from '../core/utils.js';
import {
  getActiveSession, getSession, setActiveSession,
  createSession, appendMessage, getWorkflow, updateWorkflow, upsertReport, hydrateChatSession, flushReportUpload
} from '../core/store.js';
import { routesPanelHtml, taskCapabilityNotes } from '../core/formal-routes.js';
import {buildDag,dagHtml,latestTaskSteps} from '../core/dag.js';
import { STRATEGIES, preferenceRoute, routeSignature, routeMatchesExecution, createPreferenceRequest } from '../core/route-choice.js';
import {displayCost,currencyNote} from '../core/cost-display.js';
import {displayMaterialText} from '../core/material-display.js';
import {materialAuditHtml} from '../core/material-provenance.js';
import {reportIdForTask, reportHref} from '../core/report-navigation.js';
import { safeView } from '../core/execution-view.js';
import { requestRoutes, runFormal, fetchRunView, integrationStatus } from '../services/formal-integration-service.js';
import {prepareMaterialRequest} from '../services/material-service.js';
import { buildAnalysisReport, buildFinalPlanReport, buildRunReport, buildFailedRunReport, buildPendingAnalysisReport, buildFailedPreviewReport, buildPendingRunReport } from '../services/smarttoken-report.js';
import { headerActions, showToast, renderSidebarHistory } from '../components/shell.js';
import {buildConversationReport} from '../services/conversation-report.js';
import {bindReportDownloads} from '../components/report-actions.js';
import {getLanguage} from '../core/i18n.js';

const QUICK_STARTS = [
  { title:'优化客服回答',
    prompt:'请制定一个客服回答优化方案，并整理成可交付的报告。' },
  { title:'编程与复利计算',
    prompt:'请用 Python 编写复利程序，再计算本金100、利率10%、2期后的金额。' },
  { title:'订单分析 · 四步 DAG',
    prompt:'先整理订单数据，再分别计算各类商品的增长率、分析用户反馈，最后综合这些结果生成报告。' }
];

let busy = false;
let running = false;
let controller = null;
let activeId = null;
let upstreamConfigured = null;

const workflow = () => getWorkflow(activeId) || {};

function integrationOf(messageId) {
  return workflow().integrations?.[messageId] || null;
}

function storeIntegration(messageId, patch) {
  const wf = workflow();
  updateWorkflow(activeId, {
    integrations: { ...wf.integrations, [messageId]: { ...integrationOf(messageId), ...patch } }
  });
}

function collectRequest(promptText) {
  const input = document.getElementById('chat-input');
  const prompt = String(promptText ?? input.value).trim();
  if (!prompt) throw new Error('请输入任务内容');
  return {
    schema_version: '1.0',
    request_id: makeId('web').replaceAll('-', ''),
    original_prompt: prompt,
    constraints: {
      budget_usd: null,
      // Submit one formal planning request; the result always contains all three strategies.
      quality_priority: 'quality_first',
      max_subtasks: null,
      allow_split: true
    },
    generation: { temperature: 0.2, max_output_tokens: null }
  };
}

function modeBadge(mode) {
  const map = {
    real_execution: ['badge-success', '真实 Qwen 执行'],
    course_mock: ['badge-warn', '测试执行'],
    mock: ['badge-warn', '测试执行'],
    simulation_only: ['badge-warn', '仅测试'],
    unspecified: ['', '模式未标识']
  };
  const [cls, label] = map[mode] || ['', mode];
  return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

function runResultHtml(view, result, plannedRoute=null) {
  const descriptions=new Map((plannedRoute?.steps||[]).map(s=>[s.subtask_id,s]));
  const steps=latestTaskSteps(view.steps).map(s=>({...descriptions.get(s.subtask_id),...s}));
  let dag='';
  if(steps.length)try {dag=dagHtml(buildDag(steps,{phase:'executed'}),{phase:'executed'});}
  catch(error){dag=`<p class="run-error">DAG 校验失败：${escapeHtml(error.message)}</p>`;}
  const actual=view.actual_usage_complete&&typeof view.actual_total_cost_usd==='number'
    ?displayCost(view.actual_total_cost_usd,view):'—';
  const estimate=displayCost(view.estimated_total_cost_usd,plannedRoute||view);
  const mode=view.mode==='course_mock'?'测试执行':view.mode==='real_execution'?'真实执行':view.mode||'未知';
  const answered=view.mode!=='course_mock'&&view.mode!=='mock'&&view.status==='completed'&&typeof result?.final_answer==='string'&&result.final_answer.trim();
  const answer=answered?`<div class="run-answer"><strong>任务结果</strong><pre>${escapeHtml(result.final_answer)}</pre></div>`:'';
  return `<div class="run-result" aria-live="polite">
    <div class="run-head"><h3>执行结果</h3><span class="badge">${escapeHtml(mode)}</span>
      <span class="badge ${view.status==='completed'?'badge-success':'badge-warn'}">${view.status==='completed'?'完成':'失败'}</span></div>
    ${view.error?`<p class="run-error">${escapeHtml(view.error.code||'执行错误')}</p>`:''}
    ${answer}
    <div class="run-metrics"><span>预计费用 <strong>${estimate}</strong></span>
      <span>实测费用 <strong>${actual}</strong></span>
      <span>路线核对 <strong>${routeMatchesExecution(plannedRoute,view)===true?'一致':'待核对'}</strong></span></div>
    ${dag}
    <details class="run-attempts"><summary>完整调用记录（${view.steps.length} 条）</summary>
      <div class="dag-matrix-scroll"><table class="dag-task-matrix"><thead><tr>
        <th>子任务</th><th>模型</th><th>尝试</th><th>状态</th><th>预测输入/输出</th><th>实际输入/输出</th><th>来源</th>
      </tr></thead><tbody>${view.steps.map(s=>`<tr>
        <td>${escapeHtml(s.subtask_id)}</td><td>${escapeHtml(s.model_id)}</td>
        <td>${escapeHtml(s.attempt??'—')}</td><td>${escapeHtml(s.execution_status)}</td>
        <td>${escapeHtml(s.input_tokens_est??'—')} / ${escapeHtml(s.output_tokens_est??'—')}</td>
        <td>${s.actual_input_tokens??'—'} / ${s.actual_output_tokens??'—'}</td>
        <td>${escapeHtml(s.usage_source)}</td></tr>`).join('')}</tbody></table></div>
    </details>
  </div>`;
}

function preferenceName(key) {
  return STRATEGIES.find(s=>s.key===key)?.name||'均衡推荐';
}

function integrationPanel(message) {
  const data=integrationOf(message.id);
  if(!data?.preview)return '';
  const pref=data.selectedPreference||data.request.constraints.quality_priority||'quality_first';
  const topology=data.selectedTopology||'auto';
  const selectionMode=data.selectionMode||'strategy';
  const current=data.runs?.[pref];
  const selected=preferenceRoute(data.preview,pref);
  const reportId=reportIdForTask(data,pref);
  const materials=data.materials;
  const materialAudit=materialAuditHtml(materials);
  if (data.preview.planning_only===true) {
    return `<div class="integration-panel" data-message="${escapeHtml(message.id)}">
      ${materialAudit}
      ${routesPanelHtml(data.preview,{prompt:data.request.original_prompt,selectedPreference:pref,selectedTopology:topology,selectionMode})}
    </div>`;
  }
  return `<div class="integration-panel" data-message="${escapeHtml(message.id)}">
    ${materialAudit}
    ${routesPanelHtml(data.preview,{prompt:data.request.original_prompt,selectedPreference:pref,selectedTopology:topology,selectionMode})}
    <section class="exec-card">
      <div class="flow-section-heading"><h2>执行所选方案</h2><span class="badge">${escapeHtml(preferenceName(pref))}</span></div>
      <div class="exec-actions">
        <button class="btn btn-primary" type="button" data-action="run-selected" ${current||!selected||running?'disabled':''}>
          ${current?'已提交':'开始执行'}</button>
        ${current?.request&&!current.view?'<button class="btn" type="button" data-action="refresh-run">更新执行状态</button>':''}
        ${reportId?`<a class="btn" href="${reportHref(reportId)}" data-report-id="${escapeHtml(reportId)}">查看本次报告</a>`:''}
      </div>
      ${current?.stage==='preparing'?'<p class="run-state">正在准备执行…</p>':''}
      ${current?.error?`<p class="run-error">${escapeHtml(current.error)}</p>`:''}
      <div class="exec-output" data-slot="run">${current?.view?runResultHtml(current.view,current.result,preferenceRoute(current.selectedPreview||data.preview,pref)):''}</div>
    </section>
  </div>`;
}

/** If the user changes their plan after creating a final report, keep its
 * route snapshot synchronized without affecting the original comparison record. */
function refreshFinalReport(messageId) {
  const data=integrationOf(messageId);
  if(!data?.finalReportId||!data.preview?.planning_only)return;
  const report=buildFinalPlanReport({session:getSession(activeId),request:data.request,
    preview:data.preview,selectedPreference:data.selectedPreference||'quality_first',
    selectedTopology:data.selectedTopology||'auto',selectionMode:data.selectionMode||'strategy',
    reportId:data.finalReportId,createdAt:data.finalReportCreatedAt});
  upsertReport(report);
}
function openFinalReport(messageId) {
  const report=saveFinalReport(messageId);
  if(report)window.location.href=reportHref(report.id);
}
function saveFinalReport(messageId) {
  const data=integrationOf(messageId);
  if(!data?.preview?.planning_only)return;
  const report=buildFinalPlanReport({session:getSession(activeId),request:data.request,
    preview:data.preview,selectedPreference:data.selectedPreference||'quality_first',
    selectedTopology:data.selectedTopology||'auto',selectionMode:data.selectionMode||'strategy',
    reportId:data.finalReportId||null,createdAt:data.finalReportCreatedAt||null});
  upsertReport(report);
  storeIntegration(messageId,{finalReportId:report.id,finalReportCreatedAt:report.createdAt});
  return report;
}

function saveConversationReport() {
  const wf=workflow();
  const report=buildConversationReport({session:getSession(activeId),integrations:wf.integrations||{},
    reportId:wf.conversationReportId||null,createdAt:wf.conversationReportCreatedAt||null});
  upsertReport(report);
  updateWorkflow(activeId,{conversationReportId:report.id,conversationReportCreatedAt:report.createdAt});
  return report;
}

/** Both reports belong to the whole conversation and stay below its last turn. */
function renderReportFooter(session) {
  const node=document.getElementById('conversation-report-actions');
  if(!node)return;
  const latest=[...(session?.messages||[])].reverse().find(m=>integrationOf(m.id)?.preview);
  node.hidden=!latest;
  if(!latest){node.replaceChildren();return;}
  const en=getLanguage()==='en';
  const tr=(zh,enText)=>en?enText:zh;
  node.innerHTML=`<div class="conversation-report-card" data-report-scope="conversation">
    <h2>${tr('完整会话报告','Complete Conversation Report')}</h2>
    <p>${tr('包含本会话全部消息、全部方案、模型分工和依赖详情。','Includes all messages, plans, model assignments and dependencies in this conversation.')}</p>
    <div class="exec-actions"><button class="btn" type="button" data-open-report="conversation">${tr('查看完整报告','View complete report')}</button>
      <button class="btn" type="button" data-download="md" data-report-scope="conversation">${tr('下载 MD','Download MD')}</button>
      <button class="btn" type="button" data-download="pdf" data-report-scope="conversation">${tr('下载 PDF','Download PDF')}</button></div></div>
    <div class="conversation-report-card" data-report-scope="final">
    <h2>${tr('所选方案报告','Selected Plan Report')}</h2>
    <p>${tr('确认当前选择，只保留此方案的 DAG、模型、Token 和费用详情。','Confirm the current selection and retain only its DAG, models, tokens and cost details.')}</p>
    <div class="exec-actions"><button class="btn btn-primary" type="button" data-open-report="final" data-action="final-plan-report">${tr('确认并查看方案','Confirm and view plan')}</button>
      <button class="btn" type="button" data-download="md" data-report-scope="final">${tr('下载 MD','Download MD')}</button>
      <button class="btn" type="button" data-download="pdf" data-report-scope="final">${tr('下载 PDF','Download PDF')}</button></div></div>`;
  node.querySelectorAll('[data-open-report]').forEach(button=>button.addEventListener('click',async()=>{
    button.disabled=true;
    try{
      const report=button.dataset.openReport==='conversation'?saveConversationReport():saveFinalReport(latest.id);
      if(report){await flushReportUpload(report.id);window.location.href=reportHref(report.id);}
    }catch(error){showToast(error.message);}
    finally{button.disabled=false;}
  }));
  bindReportDownloads(node,button=>button.dataset.reportScope==='conversation'?saveConversationReport():saveFinalReport(latest.id));
}

function bindPanelEvents(container) {
  const root=container.querySelector('.integration-panel');
  container.querySelectorAll('.route-card-formal .route-head').forEach(head=>{
    head.addEventListener('click',()=>{
      const analysis=head.parentElement.querySelector('.route-analysis');
      if(analysis){analysis.open=true;analysis.scrollIntoView({behavior:'smooth',block:'nearest'});}
    });
  });
  container.querySelectorAll('[data-select-preference]').forEach(button=>{
    button.addEventListener('click',()=>{
      const messageId=root?.dataset.message;
      const data=integrationOf(messageId);
      if(!data||running)return;
      const pref=button.dataset.selectPreference;
      storeIntegration(messageId,{selectedPreference:pref,selectedTopology:'auto',selectionMode:'strategy'});
      // Update the existing analysis record, not a new unlinked report.
      if(data.reportId){
        const report=buildAnalysisReport({session:getSession(activeId),request:data.request,preview:data.preview,
          selectedPreference:pref,selectedTopology:'auto',selectionMode:'strategy',
          reportId:data.reportId,createdAt:data.reportCreatedAt});
        upsertReport(report);
      }
      refreshFinalReport(messageId);
      renderChat(true);
    });
  });
  container.querySelectorAll('[data-select-topology]').forEach(button=>{
    button.addEventListener('click',()=>{
      const messageId=root?.dataset.message;
      const data=integrationOf(messageId);
      if(!data?.preview?.planning_only||running)return;
      const pref=data.selectedPreference||'quality_first';
      const structure=button.dataset.selectTopology;
      const item=data.preview.topology_comparison_by_preference?.[pref]?.structures?.[structure];
      if(!item||item.status!=='feasible'||!item.route)return;
      storeIntegration(messageId,{selectedTopology:structure,selectionMode:'structure'});
      if(data.reportId){
        const report=buildAnalysisReport({session:getSession(activeId),request:data.request,preview:data.preview,
          selectedPreference:pref,selectedTopology:structure,selectionMode:'structure',
          reportId:data.reportId,createdAt:data.reportCreatedAt});
        upsertReport(report);
      }
      refreshFinalReport(messageId);
      renderChat(true);
    });
  });
  container.querySelectorAll('[data-action]').forEach(button=>{
    button.addEventListener('click',()=>{
      const messageId=root?.dataset.message;
      const action=button.dataset.action;
      if(action==='final-plan-report') openFinalReport(messageId);
      else if(action==='run-selected') void onRun(messageId);
      else if(action==='refresh-run') void onRefreshRun(messageId);
    });
  });
}

function legacyDemoPanel(message) {
  const turn = workflow().demoTurns?.[message.id];
  if (!turn) return '';
  const routes = turn.plan?.recommendations?.flatMap(g => g.routes || []) || [];
  const models = [...new Set(routes.flatMap(r => (r.steps || []).map(s => s.model_id)))];
  const answer = turn.result?.example_answer || '';
  return `<details class="legacy-demo">
    <summary><span class="badge badge-warn">历史测试示例</span> 旧 Optimization 测试示例 · 非本次 ML 分类 · 非本次 Predictor 推理</summary>
    ${answer ? `<pre class="legacy-answer">${escapeHtml(answer)}</pre>` : ''}
  </details>`;
}

function buildMessage(message) {
  const row = document.createElement('div');
  if (message.role === 'user') {
    row.className = 'message message-user';
    const bubble = document.createElement('div');
    bubble.className = 'user-bubble';
    bubble.textContent = displayMaterialText(message.content);
    row.append(bubble);
    return row;
  }
  row.className = 'message message-assistant';
  row.innerHTML = `
    <div class="assistant-avatar"><img src="./assets/smartspace-mark.png" alt="" /></div>
    <div class="assistant-content">
      <div class="assistant-name">SmartToken</div>
      <div class="assistant-text"></div>

      <div class="assistant-panel"></div>
    </div>`;
  row.querySelector('.assistant-text').innerHTML = safeInlineMarkdown(message.content);
  if(['任务规划完成。请选择策略并查看规划报告。','任务分析完成，请比较路线并选择执行。'].includes(message.content))
    row.querySelector('.assistant-text').setAttribute('data-i18n-ui','');
  const panel = row.querySelector('.assistant-panel');
  panel.innerHTML = legacyDemoPanel(message) + integrationPanel(message);
  if(!panel.innerHTML&&['任务规划完成。请选择策略并查看规划报告。','任务分析完成，请比较路线并选择执行。'].includes(message.content)){
    const en=getLanguage()==='en';
    panel.innerHTML=`<p class="chat-recovery-status" role="status">${en?'The saved plan has not loaded. Restore it from the saved task record.':'保存的方案尚未加载，请从任务记录恢复。'}</p><button class="btn" type="button" data-recover-conversation>${en?'Restore saved plan':'恢复保存的方案'}</button>`;
    panel.querySelector('[data-recover-conversation]').addEventListener('click',async event=>{
      event.currentTarget.disabled=true;
      await hydrateChatSession(activeId);renderChat(true);
    });
  }
  if (panel.querySelector('.integration-panel')) bindPanelEvents(panel);
  return row;
}

function setComposerState() {
  const input = document.getElementById('chat-input');
  const btn = document.getElementById('send-btn');
  if (!input || !btn) return;
  input.disabled = busy;
  const files=document.getElementById('chat-files');
  if(files)files.disabled=busy;
  btn.innerHTML = busy ? icon('stop') : icon('arrowUp');
  btn.disabled = !busy && !input.value.trim();
  btn.setAttribute('aria-label', busy ? '停止生成' : '发送消息');
}

function resizeComposer() {
  const input = document.getElementById('chat-input');
  input.style.height = 'auto';
  input.style.height = Math.min(input.scrollHeight, 180) + 'px';
}

function renderChat(preserveScroll=false) {
  const oldScroll=document.getElementById('chat-scroller')?.scrollTop||0;
  const session = getSession(activeId);
  const scroller = document.getElementById('chat-scroller');
  const welcome = document.getElementById('chat-welcome');
  const thread = document.getElementById('chat-thread');
  const title = document.getElementById('thread-title');
  const hasMessages = !!session?.messages.length;
  welcome.hidden = hasMessages;
  thread.hidden = !hasMessages;
  scroller.classList.toggle('empty', !hasMessages);
  title.textContent = session?.title || '当前对话';
  if(session?.title)title.setAttribute('data-i18n-skip','');
  else title.removeAttribute('data-i18n-skip');
  // When a plan fills the workspace, shrink the composer into a small
  // "new task" control. Never overlay or obscure the last DAG/table rows.
  const composerRegion=document.getElementById('chat-composer-region');
  const hasPlannedResult=(session?.messages||[]).some(m=>!!integrationOf(m.id)?.preview);
  const hasTypedInput=!!document.getElementById('chat-input')?.value.trim();
  composerRegion?.classList.toggle('has-result',hasPlannedResult);
  if(hasPlannedResult&&!hasTypedInput&&!composerRegion?.dataset.userExpanded&&!busy)
    composerRegion?.classList.add('collapsed');
  else composerRegion?.classList.remove('collapsed');
  const messagesNode = document.getElementById('messages');
  messagesNode.replaceChildren();
  for (const message of session?.messages || []) messagesNode.append(buildMessage(message));
  renderReportFooter(session);
  if (busy) {
    const typing = document.createElement('div');
    typing.className = 'message message-assistant';
    typing.innerHTML = '<div class="assistant-avatar"><img src="./assets/smartspace-mark.png" alt="" /></div><div class="assistant-content"><div class="assistant-name">SmartToken</div><div class="typing" aria-label="正在进行四人分析"><span></span><span></span><span></span></div></div>';
    messagesNode.append(typing);
  }
  setComposerState();
  renderSidebarHistory('chat');
  requestAnimationFrame(() => { scroller.scrollTop = preserveScroll?oldScroll:scroller.scrollHeight; });
}

async function onSend(prompt) {
  if(busy){controller?.abort();return;}
  const input=document.getElementById('chat-input');
  const content=String(typeof prompt==='string'?prompt:input.value).trim();
  if(!content)return;
  let request;
  try {request=collectRequest(content);}
  catch(error){showToast(error.message);return;}
  const files=Array.from(document.getElementById('chat-files')?.files||[]);
  if(typeof prompt!=='string'){input.value='';resizeComposer();}
  const region=document.getElementById('chat-composer-region');
  if(region)delete region.dataset.userExpanded;
  appendMessage(activeId,'user',content);
  const pending=buildPendingAnalysisReport({session:getSession(activeId),request});
  upsertReport(pending);
  busy=true;
  controller=new AbortController();
  setComposerState();renderChat();
  const owner=activeId;
  try{
    const prepared=await prepareMaterialRequest(request,files,{signal:controller.signal});
    request=prepared.request;
    const preview=await requestRoutes(request,{signal:controller.signal,reportContext:{...pending,materials:prepared.materials}});
    if(prepared.materials)preview.materials=prepared.materials;
    const message=appendMessage(owner,'assistant',preview.planning_only?'任务规划完成。请选择策略并查看规划报告。':'任务分析完成，请比较路线并选择执行。');
    const session=getSession(owner);
    const analysisReport=buildAnalysisReport({session,request,preview,
      selectedPreference:request.constraints.quality_priority,selectionMode:'strategy',
      reportId:pending.id,createdAt:pending.createdAt});
    upsertReport(analysisReport);
    storeIntegrationFor(owner,message.id,{
      request,preview,selectedPreference:request.constraints.quality_priority,
      materials:prepared.materials,
      selectedTopology:'auto',selectionMode:'strategy',
      reportId:analysisReport.id,reportCreatedAt:analysisReport.createdAt,runs:{}
    });
    try{await flushReportUpload(analysisReport.id);}catch(error){showToast(error.message);}
    const fileInput=document.getElementById('chat-files');
    if(fileInput)fileInput.value='';
  }catch(error){
    if(error.name==='AbortError') {
      const cancelled=buildFailedPreviewReport({session:getSession(owner),request,
        error:'用户已取消分析',reportId:pending.id,createdAt:pending.createdAt});
      cancelled.request.status='cancelled';
      upsertReport(cancelled);
      showToast('已停止分析，记录已保存');
    } else {
      console.error(error);
      const failure=buildFailedPreviewReport({session:getSession(owner),request,error,
        reportId:pending.id,createdAt:pending.createdAt});
      upsertReport(failure);
      appendMessage(owner,'assistant','分析失败：'+(error.message||'服务不可用'));
      showToast('分析失败，已记录错误');
    }
  }finally{
    busy=false;controller=null;renderChat();
    if(!document.getElementById('chat-composer-region')?.classList.contains('collapsed'))input.focus({preventScroll:true});
  }
}

function storeIntegrationFor(sessionId,messageId,patch){
  const wf=getWorkflow(sessionId)||{};
  updateWorkflow(sessionId,{
    integrations:{...wf.integrations,[messageId]:{...(wf.integrations?.[messageId]||{}),...patch}}
  });
}

function saveRunReport(messageId,pref,entry) {
  const data=integrationOf(messageId);
  const session=getSession(activeId);
  const props={session,request:entry.request,preview:data.preview,selectedPreference:pref,
    selectedPreview:entry.selectedPreview,previewRequestId:data.request.request_id,
    reportId:entry.reportId,createdAt:entry.reportCreatedAt};
  const report=entry.view
    ?buildRunReport({...props,result:entry.result,view:entry.view})
    :buildFailedRunReport({...props,error:entry.error});
  upsertReport(report);
  return {...entry,reportId:report.id,reportCreatedAt:report.createdAt};
}

async function onRun(messageId){
  if(running){showToast('已有执行正在进行');return;}
  const data=integrationOf(messageId);
  if(!data?.preview)return;
  const pref=data.selectedPreference||'quality_first';
  if(data.runs?.[pref]){showToast('本策略已有运行记录；请打开报告或选择其他策略');return;}
  const expected=preferenceRoute(data.preview,pref);
  if(!expected){showToast('当前策略无可行路线');return;}
  const original=data.request;
  const reqId=pref===original.constraints.quality_priority
    ?original.request_id:makeId('web').replaceAll('-','');
  const request=createPreferenceRequest(original,pref,reqId);
  const pending=buildPendingRunReport({session:getSession(activeId),request,preview:data.preview,
    selectedPreference:pref,previewRequestId:original.request_id});
  upsertReport(pending);
  storeIntegration(messageId,{runs:{...(data.runs||{}),[pref]:{
    request,reportId:pending.id,reportCreatedAt:pending.createdAt,stage:'preparing'}}});
  running=true;renderChat();
  let actuallySubmitted=false;
  try{
    // Preview and execute share the SAME constraints and request_id. If the
    // candidate pool changed, don't silently execute an unreviewed route.
    const selectedPreview=await requestRoutes(request);
    const latest=preferenceRoute(selectedPreview,pref);
    if(routeSignature(latest)!==routeSignature(expected)){
      const changed=buildFailedRunReport({session:getSession(activeId),request,
        preview:data.preview,error:'执行前路线发生变化，未发送执行请求',selectedPreference:pref,
        reportId:pending.id,createdAt:pending.createdAt,
        previewRequestId:original.request_id});
      changed.request.status='preview_changed';changed.run.status='preview_changed';
      upsertReport(changed);
      storeIntegration(messageId,{runs:{...(data.runs||{}),[pref]:{
        request,error:'路线已变化，未执行',reportId:pending.id,reportCreatedAt:pending.createdAt}}});
      showToast('路线已变化，已记录；请重新分析该任务');
      const refreshed={...selectedPreview,request_id:original.request_id};
      storeIntegration(messageId,{preview:refreshed});
      const report=buildAnalysisReport({session:getSession(activeId),request:original,
        preview:refreshed,selectedPreference:pref,reportId:data.reportId,createdAt:data.reportCreatedAt});
      upsertReport(report);
      return;
    }
    actuallySubmitted=true;
    const result=await runFormal(request);
    let entry={request,selectedPreview,result,reportId:pending.id,reportCreatedAt:pending.createdAt};
    try{
      const raw=await fetchRunView(result.request_id);
      entry.view=safeView(raw,request);
    }catch(error){
      entry.error='执行已提交，但运行回执尚未核验。请在本次任务记录里查询，避免重复执行：'+error.message;
    }
    entry=saveRunReport(messageId,pref,entry);
    storeIntegration(messageId,{runs:{...data.runs,[pref]:entry}});
    showToast(entry.view?'执行记录已同步到报告中心':'执行已提交；等待原 ID 回执核验');
  }catch(error){
    console.error(error);
    if(actuallySubmitted){
      // After a failed/unknown run response, never automatically retry under
      // another ID: the upstream may already have executed a paid call.
      const entry=saveRunReport(messageId,pref,{request,reportId:pending.id,reportCreatedAt:pending.createdAt,
        error:'执行响应未知，请在本次任务记录中核验：'+error.message});
      storeIntegration(messageId,{runs:{...data.runs,[pref]:entry}});
      showToast('已保存执行异常；避免重复请求');
    }else{
      const entry=saveRunReport(messageId,pref,{request,reportId:pending.id,reportCreatedAt:pending.createdAt,
        error:'执行前预览失败，未调用执行接口：'+error.message});
      storeIntegration(messageId,{runs:{...(data.runs||{}),[pref]:entry},previewError:error.message});
      showToast('执行前预览失败，已记录错误');
    }
  }finally{running=false;renderChat();}
}

async function onRefreshRun(messageId){
  const data=integrationOf(messageId);
  const pref=data?.selectedPreference||'quality_first';
  const entry=data?.runs?.[pref];
  if(!entry?.request||entry.view)return;
  try{
    const raw=await fetchRunView(entry.request.request_id);
    const view=safeView(raw,entry.request);
    const result=entry.result||{request_id:entry.request.request_id,status:view.status};
    const next=saveRunReport(messageId,pref,{...entry,result,view,error:null});
    storeIntegration(messageId,{runs:{...data.runs,[pref]:next}});
    renderChat();showToast('原执行记录已核验并同步到报告');
  }catch(error){showToast('仍无法读取原回执：'+error.message);}
}

export async function initChatPage() {
  const requestedId = getSearchParams().get('chat');
  document.getElementById('page-view').innerHTML='<p class="chat-recovery-status" role="status">'+(getLanguage()==='en'?'Restoring conversation…':'正在恢复会话…')+'</p>';
  const recovery=await hydrateChatSession(requestedId||getActiveSession()?.id||null);
  if (requestedId && getSession(requestedId)) setActiveSession(requestedId);
  if(recovery.sessionId)setActiveSession(recovery.sessionId);
  let session = getActiveSession();
  if (!session) session = createSession();
  activeId = session.id;
  headerActions(`
    <a class="btn" href="./reports.html">${icon('report',{size:'small'})} 运行记录</a>
  `);
  const view = document.getElementById('page-view');
  view.innerHTML = `
    <div class="chat-page">
      <div class="chat-scroller" id="chat-scroller">
        <section class="welcome" id="chat-welcome" aria-label="欢迎页面">
          <div class="welcome-mark"><img src="./assets/smartspace-mark.png" alt="SmartToken" /></div>
          <h1><span class="intro-line">输入一个任务，</span><span class="intro-line">比较三种模型规划。</span></h1>
          <div class="suggestions" id="suggestions"></div>
        </section>
        <section class="chat-thread" id="chat-thread" hidden>
          <div class="thread-heading"><div><h2 id="thread-title">当前会话</h2></div></div>
          <div id="messages" aria-live="polite"></div>
          <section class="conversation-report-actions" id="conversation-report-actions" hidden></section>
        </section>
      </div>
      <div class="composer-region" id="chat-composer-region">
        <button class="composer-toggle" id="composer-toggle" type="button" aria-expanded="false">＋ 新任务</button>
        <div class="composer">
          <label class="sr-only" for="chat-input">输入你的任务</label>
          <textarea id="chat-input" rows="2" placeholder="描述你的任务，可添加图片或文件"></textarea>
          <details class="composer-advanced composer-materials"><summary>图片 / 文件</summary>
            <label for="chat-files">参考材料</label>
            <input id="chat-files" type="file" multiple accept=".txt,.md,.csv,.json,.pdf,.docx,.xlsx,.png,.jpg,.jpeg" />
            <p class="pipeline-footnote">最多 4 个文件，单个不超过 4 MB，总计不超过 8 MB。</p>
          </details>
          <div class="composer-meta">
            <small id="composer-hint"></small>
            <div class="composer-actions"><button type="button" class="send-button" id="send-btn" aria-label="发送消息" disabled>${icon('arrowUp')}</button></div>
          </div>
        </div>

      </div>
    </div>`;
  const cards = document.getElementById('suggestions');
  QUICK_STARTS.forEach(item => {
    const btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'suggestion';
    const strong = document.createElement('strong');
    strong.textContent = item.title;
    btn.append(strong);
    btn.addEventListener('click', () => onSend(item.prompt));
    cards.append(btn);
  });
  const input = document.getElementById('chat-input');
  document.getElementById('composer-toggle').addEventListener('click',()=>{
    const region=document.getElementById('chat-composer-region');
    region.dataset.userExpanded='true';
    region.classList.remove('collapsed');
    document.getElementById('composer-toggle').setAttribute('aria-expanded','true');
    input.focus({preventScroll:true});
  });
  input.addEventListener('input', () => { resizeComposer(); setComposerState(); });
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
      e.preventDefault(); onSend();
    }
  });
  document.getElementById('send-btn').addEventListener('click', () => onSend());
  integrationStatus().then(status => {
    if (!status.real_configured) {
      showToast('未连接任务服务');
      upstreamConfigured = false;
    } else upstreamConfigured = true;
  }).catch(() => { upstreamConfigured = false; });
  renderChat();
  resizeComposer();
  window.addEventListener('smarttoken:languagechange',()=>{
    renderChat(true);
    const note=document.getElementById('currency-note');if(note)note.textContent=currencyNote();
  });
}
