import {materialDisplayCopy} from '../core/material-display.js';
/* Report detail / download screen — report.html */
import { icon } from '../core/icons.js';
import { getReport, getSession, syncReportsFromServer, invalidateStoreCache, getJournalStatus } from '../core/store.js';
import {reportAvailabilityHtml,reportDisplayVersion} from '../core/report-availability.js';
import { formatDate, escapeHtml, metricPercent, formatNumber, getSearchParams } from '../core/utils.js';
import { headerActions, renderSidebarHistory } from '../components/shell.js';
import { bindReportDownloads } from '../components/report-actions.js';
import {buildDag,dagHtml,taskPlanSteps,latestTaskSteps} from '../core/dag.js';
import {displayCost} from '../core/cost-display.js';
import {selectedCandidateEvidence} from '../services/evidence-summary.js';
import {candidateEvidenceTableHtml} from '../services/candidate-evidence-view.js';
import {selectedRouteOverviewHtml,topologyComparisonHtml,routesPanelHtml} from '../core/formal-routes.js';
import {materialAuditHtml} from '../core/material-provenance.js';
import {isConversationReport,reportPreviewFromAnalysis} from '../services/conversation-report.js';
import {getLanguage} from '../core/i18n.js';
import {routeSignature} from '../core/route-choice.js';
import {prepareReportLanguage,reportLanguageError} from '../services/report-language.js';

function modeLabel(mode) {
  return ({course_mock:'模拟执行',mock:'模拟执行',real_execution:'真实执行',pending:'待执行',unavailable:'未完成'})[mode] || '未核验';
}

function safeDagReport(steps,{phase='preview',showMatrix=true}={}) {
  if(!Array.isArray(steps)||!steps.length)return '<p class="pipeline-footnote">本记录没有可显示的任务 DAG。</p>';
  try{return dagHtml(buildDag(steps,{phase}),{phase,showMatrix});}
  catch(error){return `<p class="run-error">DAG 校验失败：${escapeHtml(error.message)}</p>`;}
}

function reportLyPlan(report){
  const plan=report.task_plan;
  const steps=taskPlanSteps(plan);
  if(!steps.length)return '';
  return `<section class="report-section"><div class="section-label">01 / ML TASK PLAN</div>
    <h2>${report.planning_diagnostics?.llm_applied?'LLM 语义任务计划':'ML 原始拆分与依赖'}</h2>
    <p>这里展示原始 TaskPlan 的逻辑任务与 depends_on；模型、Token 和是否采用 Split 由后续路线优化决定。</p>
    ${safeDagReport(steps,{showMatrix:false})}
    <div class="ly-task-outline">${steps.map(s=>`<div class="ly-task-row"><strong>${escapeHtml(s.subtask_id)}</strong>
      <span>${escapeHtml(s.instruction||'任务说明未返回')}</span>
      <small>依赖 ${escapeHtml((s.depends_on||[]).join('、')||'无')} · ${escapeHtml((s.dimensions||[]).join('、')||'未命中')}</small></div>`).join('')}</div></section>`;
}

function getSourceMeta(report) {
  if (report.type === 'smarttoken_run') return {
    badge:'badge-success', label:'运行报告',
    note:'执行信息来自本次任务的后端回执。'
  };
  if (report.type === 'analysis_preview') return {
    badge:'badge-blue', label:'分析预览报告',
    note:'数据来自正式 /api/v1/routes 路线预览，尚未执行模型任务。'
  };
  if (report.source === 'example') return {
    badge:'badge-warn', label:'演示样例',
    note:'这份报告包含虚构的演示数值，仅用于说明产品界面和交付格式，不能当作真实 token 或满意度结果。'
  };
  if (report.source === 'backend') return {
    badge:'badge-success', label:'后端生成',
    note:'报告由后端返回；交付前请核查模型用量、样本范围和质量评测口径。'
  };
  return {
    badge:'', label:'对话草稿',
    note:'当前版本从对话提取行动建议，尚无真实 usage/满意度结果，因此指标保留为空。'
  };
}

function routesHtml(report) {
  if(!report.routes?.length)return '';
  return `<section class="report-section">
    <div class="section-label">RUN / ROUTES</div>
    <h2>路线与 DAG</h2>
    ${(report.routes||[]).map(route=>`
      <article class="phase-row">
        <span class="phase-no">${escapeHtml(route.plan_type)}</span>
        <div>
          <strong>${escapeHtml(route.label||'路线')}${route.preferences?.length?' · 同时属于'+escapeHtml(route.preferences.join(' / ')+' 推荐'):''}</strong>
          <p>完整预计费用：${escapeHtml(displayCost(route.estimated_total_cost_usd,route))} · 质量证据：${escapeHtml(route.quality_evidence_status||'未知')}</p>
          <pre style="white-space:pre-wrap">${escapeHtml(route.dag_text||'')}</pre>
          ${(route.steps||[]).map(s=>`<p class="pipeline-footnote">${escapeHtml(s.subtask_id)} → ${escapeHtml(s.model_id)} · ${escapeHtml(s.function||'')} · 依赖 ${escapeHtml((s.depends_on||[]).join('、')||'无')} · 预计 ${escapeHtml(s.input_tokens_est??'—')}/${escapeHtml(s.output_tokens_est??'—')} Token</p>`).join('')}
        </div>
      </article>`).join('')}
    <p class="pipeline-footnote">费用与 Token 为预测值；质量为历史代理或未知，不是答案正确率。</p>
  </section>`;
}

function runHtml(report) {
  const run=report.run;
  if(!run)return '';
  return `<section class="report-section">
    <div class="section-label">RUN / EXECUTION</div>
    <h2>执行结果</h2>
    <p>状态：${escapeHtml(run.status)} · 模式：${escapeHtml(modeLabel(run.mode))} · 选路：${escapeHtml(run.selected_plan||'未知')}</p>
    <p>Provider Actual 费用：${escapeHtml(typeof run.actual_total_cost_usd==='number'?displayCost(run.actual_total_cost_usd,run):'未知（无完整回执）')} · 预计费用：${escapeHtml(typeof run.estimated_total_cost_usd==='number'?displayCost(run.estimated_total_cost_usd,run):'未知')}</p>
    
    ${(run.steps||[]).map(s=>`<div class="info-row"><span>${escapeHtml(s.subtask_id)} · ${escapeHtml(s.model_id)} · ${escapeHtml(s.execution_status)}</span>
      <strong>预计 ${formatNumber(s.input_tokens_est)}/${formatNumber(s.output_tokens_est)} · Actual ${s.actual_input_tokens===null?'未知':formatNumber(s.actual_input_tokens)}/${s.actual_output_tokens===null?'未知':formatNumber(s.actual_output_tokens)}（${escapeHtml(s.usage_source)}）</strong></div>`).join('')}
    ${run.dag_text?`<pre style="white-space:pre-wrap">${escapeHtml(run.dag_text)}</pre>`:''}
    <p class="pipeline-footnote">${escapeHtml(run.preview_recompute_note||'')}</p>
  </section>`;
}

function formalSections(report) {
  if(!report.understanding&&!report.run)return '';
  const u=report.understanding||{};
  const opt=report.optimization||{};
  const run=report.run;
  const con=report.conclusion||{};
  const top=opt.routes?.[0];
  return `
  <section class="report-section"><div class="section-label">01 / TASK</div><h2>任务理解</h2>
    <p>${escapeHtml(u.task_summary||'')}</p>
    <div class="info-row"><span>ML 分类维度</span><strong>${escapeHtml((u.dimensions||[]).join('、')||'未分类')}</strong></div>
    <div class="info-row"><span>Direct / Split</span><strong>${escapeHtml(u.plan_shape||u.plan_type||'未知')}</strong></div>
    ${u.dag_text?`<pre style="white-space:pre-wrap">${escapeHtml(u.dag_text)}</pre>`:''}
  </section>
  <section class="report-section"><div class="section-label">02 / OPTIMIZATION</div><h2>候选与优化</h2>
    <div class="info-row"><span>当前可调用模型</span><strong>${escapeHtml(opt.callable_model||'未知')}</strong></div>
    ${opt.candidate_note?`<p class="pipeline-footnote">${escapeHtml(opt.candidate_note)}</p>`:''}
    <p class="pipeline-footnote">排序依据：${escapeHtml(opt.ranking_basis||'证据不足')}</p>
    ${(opt.routes||[]).map(r=>`<div class="phase-row"><span class="phase-no">${escapeHtml(r.plan_type)}</span>
      <div><strong>${escapeHtml(r.label)}${r.preferences?.length?' · 同时属于 '+escapeHtml(r.preferences.join(' / ')+' 推荐'):''}</strong>
      <p>完整预计费用：${escapeHtml(displayCost(r.estimated_total_cost_usd,r))} · 质量证据：${escapeHtml(r.quality_evidence_status||'未知')}</p>
      ${(r.steps||[]).map(s=>`<p class="pipeline-footnote">${escapeHtml(s.subtask_id)} → ${escapeHtml(s.model_id)} · 预计 ${formatNumber(s.input_tokens_est)}/${formatNumber(s.output_tokens_est)} Token · 依赖 ${escapeHtml((s.depends_on||[]).join('、')||'无')}</p>`).join('')}</div></div>`).join('')}
    ${(opt.differences||[]).map(d=>`<p class="pipeline-footnote">${escapeHtml(typeof d==='string'?d:d.label+'：'+d.note)}</p>`).join('')}
  </section>
  ${run?`<section class="report-section"><div class="section-label">03 / EXECUTION</div><h2>执行情况</h2>
    <div class="info-row"><span>是否执行</span><strong>是</strong></div>
    <div class="info-row"><span>模式</span><strong>${escapeHtml(modeLabel(run.mode))}</strong></div>
    <div class="info-row"><span>正式选路</span><strong>${escapeHtml(run.selected_plan||'未知')}（/run 重新计算 Top-1）</strong></div>
    ${run.preview_route_label?`<div class="info-row"><span>预览路线</span><strong>${escapeHtml(run.preview_route_label)}${top&&run.preview_route_label!==top.label?'（与执行路线不同）':'（与执行路线相同）'}</strong></div>`:''}
    
    ${(run.steps||[]).map(s=>`<div class="info-row"><span>${escapeHtml(s.subtask_id)} · ${escapeHtml(s.model_id)} · ${escapeHtml(s.execution_status)}</span>
      <strong>预计 ${formatNumber(s.input_tokens_est)}/${formatNumber(s.output_tokens_est)} · Actual ${s.actual_input_tokens===null?'未知':formatNumber(s.actual_input_tokens)}/${s.actual_output_tokens===null?'未知':formatNumber(s.actual_output_tokens)}（${escapeHtml(s.usage_source)}）</strong></div>`).join('')}
    <p class="pipeline-footnote">Provider Actual 费用：${escapeHtml(typeof run.actual_total_cost_usd==='number'?displayCost(run.actual_total_cost_usd,run):'未知（无完整回执）')} · 完整回执核验：${run.actual_usage_complete?'通过':'未通过或未知'}</p>
  </section>`:`<section class="report-section"><div class="section-label">03 / EXECUTION</div><h2>执行情况</h2><p>本报告为分析预览，尚未执行模型任务；不虚构执行日志。</p></section>`}
  <section class="report-section"><div class="section-label">04 / CONCLUSION</div><h2>结论与限制</h2>
    <p><strong>系统已完成：</strong></p>
    ${(con.completed||[]).map(c=>`<p class="pipeline-footnote">✓ ${escapeHtml(c)}</p>`).join('')}
    <p style="margin-top:14px"><strong>预测与真实测量：</strong>${escapeHtml(con.prediction_vs_measured||'')}</p>
    <p><strong>限制：</strong></p>
    ${(con.limitations||[]).map(l=>`<p class="pipeline-footnote">- ${escapeHtml(l)}</p>`).join('')}
    <details style="margin-top:12px"><summary>技术详情</summary>${routesHtml(report)}${runHtml(report)}<p class="pipeline-footnote">${escapeHtml(report.methodology||'')}</p></details>
  </section>`;
}

function buildRecommendations(report) {
  return (report.recommendations||[]).map((rec,index)=>`
    <article class="recommendation-item">
      <div class="recommendation-head">
        <span class="badge ${rec.priority==='P1'?'badge-blue':''}">${escapeHtml(rec.priority||'P2')}</span>
        <strong>${String(index+1).padStart(2,'0')} · ${escapeHtml(rec.title)}</strong>
      </div>
      <p>${escapeHtml(rec.reason)}</p>
      <ul>${(rec.steps||[]).map(step=>`<li>${escapeHtml(step)}</li>`).join('')}</ul>
      <div class="validation">${icon('check',{size:'small'})} 验证方式：${escapeHtml(rec.validation||'需结合业务数据评估')}</div>
    </article>`).join('');
}

function analysisHtml(report) {
  const analysis=report.analysis;
  if(!analysis?.subtasks?.length)return '';
  const steps=analysis.subtasks.map(step=>`
    <div class="phase-row">
      <span class="phase-no">${escapeHtml(step.step_id)}</span>
      <div>
        <strong>Step ${escapeHtml(step.order)} · ${escapeHtml(step.dimensions.join(' / '))}</strong>
        <p style="white-space:pre-wrap">${escapeHtml(step.prompt_template)}</p>
        <p>depends_on：${escapeHtml(step.depends_on.join(', ')||'无')}</p>
      </div>
    </div>`).join('');
  const predictions=(analysis.estimates||[]).map(e=>
    `<div class="info-row"><span>${escapeHtml(e.step_id)} · ${escapeHtml(e.model_id)}</span>
       <strong>${formatNumber(e.predicted_output_tokens)} 预测输出 Token</strong></div>`).join('');
  return `<section class="report-section">
    <div class="section-label">06 / ML & DL ANALYSIS</div>
    <h2>任务拆分与 Token 预测（附录）</h2>
    <p>Prompt ID：${escapeHtml(analysis.prompt_id)} · ${escapeHtml(analysis.planning_method)}；此处仅展示快照，不将预测结果当作真实计费数据。</p>
    ${steps}
    <div style="margin-top:15px">
      <h3 style="font-size:13px">候选模型预测</h3>
      ${predictions||'<p>尚无 DL 预测结果。</p>'}
    </div>
    <p style="margin-top:14px">执行状态：${escapeHtml(analysis.execution_status||'not_started')}。实际输入和输出 Token 以独立执行日志为准。</p>
  </section>`;
}

function officialEvidenceReportSection(report){
  const rows=selectedCandidateEvidence(report);
  if(!rows.length)return '';
  const tasks=new Map();
  for(const row of rows){
    if(!tasks.has(row.subtaskId))tasks.set(row.subtaskId,[]);
    tasks.get(row.subtaskId).push(row);
  }
  const assignments=new Map((report.selection?.planned_route?.steps||[]).map(
    step=>[step.subtask_id,step.model_id]));
  return `<section class="report-section"><div class="flow-section-heading"><h2>各 Task · Top 3 模型选择依据</h2>
    <span class="badge">${tasks.size} 个任务 · 各展示最多 3 个模型</span></div>
    ${[...tasks.entries()].map(([subtaskId,group])=>`<details class="route-analysis"><summary>${escapeHtml(subtaskId)} · 查看模型排名、能力与预计费用</summary>
      ${candidateEvidenceTableHtml(group,{selectedModelId:assignments.get(subtaskId),preference:report.selection?.preference,
      budgetVerified:!!report.optimization?.candidate_top3_by_preference?.[report.selection?.preference]})}</details>`).join('')}
    </section>`;
}


function formalDetail(report) {
  const session=getSession(report.sessionId);
  const route=report.selection?.planned_route;
  const run=report.run;
  const finalOnly=report.report_purpose==='final_plan';
  const status=report.request?.status||run?.status||'unknown';
  const source=report.planning_diagnostics?.llm_applied?'LLM 语义规划 + ML 分类':report.planning_diagnostics?.rule_fallback_applied?'ML → 明确规则补全':'ML';
  const money=(n,basis)=>displayCost(n,basis);
  const predicted=route?.steps?.reduce((n,s)=>n+(s.input_tokens_est||0)+(s.output_tokens_est||0),0);
  const actual=(run?.actual_usage_complete===true)?money(run.actual_total_cost_usd,route):'—';
  const runSteps=latestTaskSteps(run?.steps||[]);
  document.getElementById('page-view').innerHTML=`<section class="reports-page">
    <div class="reports-container formal-report concise-report">
      <div class="report-detail-head">
        <div class="detail-head-main"><a class="btn btn-quiet" href="./reports.html">${icon('arrowLeft',{size:'small'})} 全部记录</a>
          <h1 class="detail-title">${finalOnly?'最终方案报告':'任务报告'}</h1><p class="detail-subtitle">${formatDate(report.updatedAt||report.createdAt)} · ${escapeHtml(report.selection?.label||'未选路线')} · ${escapeHtml(status)}</p>
        </div>
        <div class="detail-head-actions"><button class="btn" type="button" data-download="md">下载 MD</button>
          <button class="btn btn-primary" type="button" data-download="pdf">下载 PDF</button></div>
      </div>
      <p class="report-download-help">下载后可在浏览器下载记录中查看（Ctrl+J）。</p>
      <section class="formal-task-summary"><h2>任务内容</h2>
        <p data-i18n-skip>${escapeHtml(report.task_prompt||report.understanding?.task_summary||'—')}</p>
      </section>
      ${report.error||run?.error?`<p class="run-error">${escapeHtml(report.error||run?.error)}</p>`:''}
      ${materialAuditHtml(report.materials)}
      ${report.planning_diagnostics?.llm_applied?`<section class="report-section"><h2>LLM 语义任务计划</h2><p><span>LLM 语义规划 + ML 分类</span> · <span data-i18n-skip>${escapeHtml(report.planning_diagnostics.model)}</span></p><p>任务计划尚未执行；Optimization 独立比较 Direct 与 Split。</p>${(report.planning_diagnostics.missing_inputs||[]).length?`<p><span>执行前需补充</span>：<span data-i18n-skip>${escapeHtml(report.planning_diagnostics.missing_inputs.join('；'))}</span></p>`:''}</section>`:''}
      <div class="kpi-grid formal-report-metrics">
        <div class="kpi-card"><div class="kpi-title">执行结构</div><div class="kpi-value kpi-small">${route?.plan_type==='split'?'Split · '+route.steps.length+' 步':route?.plan_type==='direct'?'Direct':'—'}</div></div>
        <div class="kpi-card"><div class="kpi-title">预测 Token</div><div class="kpi-value kpi-small mono">${predicted??'—'}</div></div>
        <div class="kpi-card"><div class="kpi-title">预计费用 / 实际费用</div><div class="kpi-value kpi-small mono">${money(route?.estimated_total_cost_usd,route)} / ${actual}</div></div>
      </div>
      ${route?.steps?.length?`<section class="report-section"><h2>所选总路线 · 采用模型清单</h2>${selectedRouteOverviewHtml(route)}</section>`:''}
      ${finalOnly?'':officialEvidenceReportSection(report)}
      ${!finalOnly&&report.optimization?.planning_only?topologyComparisonHtml({topology_comparison_by_preference:report.optimization.topology_comparison_by_preference},report.selection?.preference||'balanced'):''}
      ${route?.steps?.length?`<section class="report-section"><h2>当前方案 DAG · 模型与 Token</h2>${safeDagReport(route.steps)}</section>`:''}
      ${run?`<section class="report-section"><div class="flow-section-heading"><h2>执行与回执</h2><span class="badge">${escapeHtml(modeLabel(run.mode))}</span></div>
        
        ${run?.final_answer_real?`<pre class="report-answer">${escapeHtml(run.final_answer_real)}</pre>`:''}
        ${runSteps.length?safeDagReport(runSteps,{phase:'executed'}):'<p>等待执行回执</p>'}
      </section>`:''}
      <div class="report-tail">
        ${session?`<a class="btn" href="./index.html?chat=${encodeURIComponent(session.id)}">返回当前任务</a>`:''}
      </div>
    </div></section>`;
}

export function conversationDetailHtml(report,language=getLanguage()) {
  const en=language==='en',tr=(zh,english)=>en?english:zh;
  const roles=en?{user:'User',assistant:'Assistant',system:'System',tool:'Tool'}:{user:'用户',assistant:'助手',system:'系统',tool:'工具'};
  return `<section class="reports-page"><div class="reports-container formal-report conversation-report">
    <div class="report-detail-head"><div class="detail-head-main">
      <a class="btn btn-quiet" href="./reports.html">${tr('全部记录','All Records')}</a>
      <h1 class="detail-title">${tr('对话报告','Conversation Report')}</h1>
      <p class="detail-subtitle">${formatDate(report.createdAt)} · ${report.conversation_turns?.length||0} ${tr('轮分析','analysis turns')}</p>
    </div><div class="detail-head-actions"><button class="btn" data-download="md" type="button">${tr('下载 MD','Download MD')}</button>
      <button class="btn btn-primary" data-download="pdf" type="button">${tr('下载 PDF','Download PDF')}</button></div></div>
    <section class="report-section"><h2>${tr('完整对话记录','Full Transcript')}</h2>
      ${(report.conversation_messages||[]).map(message=>`<article class="conversation-transcript-message"><h3>${escapeHtml(roles[message.role]||message.role)}${message.createdAt?' · '+formatDate(message.createdAt):''}</h3>
        <p data-i18n-skip style="white-space:pre-wrap">${escapeHtml(message.content||'')}</p></article>`).join('')}
    </section>
    ${(report.conversation_turns||[]).map((turn,index)=>{
      const analysis=turn.report,preview=reportPreviewFromAnalysis(analysis),selection=analysis.selection||{};
      const allRoutes=new Map((preview.routes||[]).map(route=>[routeSignature(route),route]));
      for(const comparison of Object.values(preview.topology_comparison_by_preference||{}))
        for(const option of Object.values(comparison.structures||{}))
          if(option.route)allRoutes.set(routeSignature(option.route),option.route);
      const selected=routeSignature(selection.planned_route);
      const extraDags=[...allRoutes.entries()].filter(([signature])=>signature!==selected).map(([,route])=>
        `<details class="route-analysis"><summary>${tr('其他已保存路线 DAG','Other Saved Route DAG')} · ${escapeHtml(route.plan_type)} · ${escapeHtml((route.steps||[]).map(step=>step.model_id).join(' / '))}</summary>
          ${selectedRouteOverviewHtml(route)}${safeDagReport(route.steps)}</details>`).join('');
      const allEvidence=Object.entries(preview.candidate_top3_by_preference_and_topology||{}).flatMap(([preference,structures])=>
        Object.entries(structures||{}).map(([topology,shortlist])=>{
          const route=preview.topology_comparison_by_preference?.[preference]?.structures?.[topology]?.route;
          if(!route||!shortlist?.candidates_by_task)return '';
          const name=en?({cost_first:'Cost First',balanced:'Balanced',quality_first:'Quality First'})[preference]:({cost_first:'省钱优先',balanced:'均衡推荐',quality_first:'质量优先'})[preference];
          return `<details class="route-analysis"><summary>${escapeHtml(name||preference)} · ${escapeHtml(topology)} · ${tr('各任务候选模型','Candidate Models by Task')}</summary>
            ${(route.steps||[]).map(step=>`<h3>${escapeHtml(step.subtask_id)}</h3>${candidateEvidenceTableHtml(shortlist.candidates_by_task[step.subtask_id]||[],{selectedModelId:step.model_id,preference,budgetVerified:true})}`).join('')}</details>`;
        })).join('');
      const panel=routesPanelHtml(preview,{prompt:analysis.task_prompt,
        selectedPreference:selection.preference||'balanced',selectedTopology:selection.structure_choice||'auto',
        selectionMode:selection.selection_mode==='manual_structure_preview'?'structure':selection.selection_mode||'strategy'})
        .replace(/<button\b/g,'<button disabled aria-disabled="true"');
      return `<section class="report-section conversation-analysis-turn" data-conversation-turn="${escapeHtml(turn.message_id)}">
        <h2>${tr('分析轮次','Analysis Turn')} ${index+1}</h2>
        <p data-i18n-skip>${escapeHtml(analysis.task_prompt||'')}</p>
        ${materialAuditHtml(analysis.materials)}${reportLyPlan(analysis)}${panel}${extraDags}${allEvidence}</section>`;
    }).join('')}
    <div class="report-tail"><a class="btn" href="./index.html?chat=${encodeURIComponent(report.sessionId)}">${tr('返回当前任务','Return to Task')}</a></div>
  </div></section>`;
}

function renderDetail(report) {
  report=materialDisplayCopy(report);
  const unavailable=reportAvailabilityHtml(report);
  if(unavailable){document.getElementById('page-view').innerHTML=unavailable;return;}
  if(isConversationReport(report)){document.getElementById('page-view').innerHTML=conversationDetailHtml(report);return;}
  if(['smarttoken_run','analysis_preview'].includes(report.type)) { formalDetail(report); return; }
  const meta=getSourceMeta(report);
  const metrics=report.metrics||{};
  const saving=metricPercent(report);
  const q=(typeof metrics.baselineQuality==='number'&&typeof metrics.optimizedQuality==='number')
    ? `${metrics.baselineQuality} → ${metrics.optimizedQuality}` : '—';
  const session=getSession(report.sessionId);
  const root=document.getElementById('page-view');
  root.innerHTML=`
    <section class="reports-page">
      <div class="reports-container">
        <div class="report-detail-head">
          <div class="detail-head-main">
            <a class="btn btn-quiet" style="margin:0 0 20px;padding-left:0" href="./reports.html">${icon('arrowLeft',{size:'small'})} 返回报告中心</a>
            <br />
            <span class="badge ${meta.badge}">${meta.label}</span>
            <h1 class="detail-title">${escapeHtml(report.title)}</h1>
            <p class="detail-subtitle">SmartToken Optimization Report · ${escapeHtml(report.scenario||'通用对话')} · ${formatDate(report.createdAt)}</p>
          </div>
          <div class="detail-head-actions">
            <button class="btn" data-download="md" type="button">${icon('download',{size:'small'})} 下载 MD</button>
            <button class="btn btn-primary" data-download="pdf" type="button">${icon('download',{size:'small'})} 下载 PDF</button>
          </div>
        </div>
        <div class="warning-note">${icon('info',{size:'small'})}<span>${escapeHtml(meta.note)}</span></div>
        <div class="kpi-grid" style="margin:18px 0 0">
          <div class="kpi-card"><div class="kpi-title">BASELINE TOKENS</div><div class="kpi-value mono">${formatNumber(metrics.baselineTokens)}</div><div class="kpi-sub">优化前 token · ${meta.label}</div></div>
          <div class="kpi-card"><div class="kpi-title">OPTIMIZED TOKENS</div><div class="kpi-value mono">${formatNumber(metrics.optimizedTokens)}</div><div class="kpi-sub">优化后 token · ${meta.label}</div></div>
          <div class="kpi-card"><div class="kpi-title">TOKEN REDUCTION</div><div class="kpi-value mono">${saving===null?'—':saving+'%'}</div><div class="kpi-sub">${q==='—'?'质量评分：待接入':`评分变化：${q}（${escapeHtml(metrics.qualityUnit||'5 分制')}）`}</div></div>
        </div>
        <div class="detail-panels">
          <article class="report-document">
            <section class="report-section"><div class="section-label">01 / EXECUTIVE SUMMARY</div><h2>执行摘要</h2><p>${escapeHtml(report.summary)}</p></section>
            <section class="report-section"><div class="section-label">02 / FINDINGS</div><h2>关键发现</h2>
              <div class="finding-list">${(report.findings||[]).map(f=>`<div class="finding-item"><span class="finding-mark">◦</span><span>${escapeHtml(f)}</span></div>`).join('')}</div>
            </section>
            <section class="report-section"><div class="section-label">03 / RECOMMENDATIONS</div><h2>可执行优化建议</h2>${buildRecommendations(report)}</section>
            <section class="report-section"><div class="section-label">04 / IMPLEMENTATION</div><h2>实施路线图</h2>
              ${(report.roadmap||[]).map((s,i)=>`<div class="phase-row"><span class="phase-no">${String(i+1).padStart(2,'0')}</span><div><strong>${escapeHtml(s.label||'')} · ${escapeHtml(s.title||'')}</strong><p>${escapeHtml(s.detail||'')}</p></div></div>`).join('')}
            </section>
            ${formalSections(report)||`
            <section class="report-section"><div class="section-label">05 / METHODOLOGY</div><h2>方法与数据说明</h2><p>${escapeHtml(report.methodology||'请核对所有实际统计结果。')}</p></section>
            ${routesHtml(report)}
            ${runHtml(report)}`}
            ${analysisHtml(report)}
          </article>
          <aside class="detail-aside">
            <section class="aside-card">
              <h3>报告信息</h3>
              <div class="info-row"><span>报告编号</span><strong class="mono">${escapeHtml(report.id)}</strong></div>
              <div class="info-row"><span>所属会话</span><strong>${escapeHtml(session?.title||'未关联')}</strong></div>
              <div class="info-row"><span>生成时间</span><strong>${formatDate(report.createdAt)}</strong></div>
              <div class="info-row"><span>数据来源</span><strong>${meta.label}</strong></div>
              <div class="info-row"><span>评估样本数</span><strong>${formatNumber(metrics.evaluatedSamples)}</strong></div>
            </section>
            <section class="aside-card">
              <h3>导出与分享</h3>
              <div class="export-stack">
                <button class="btn" data-download="md" type="button">${icon('file',{size:'small'})} Markdown (.md)</button>
                <button class="btn btn-soft" data-download="pdf" type="button">${icon('file',{size:'small'})} PDF Document (.pdf)</button>
                ${session?`<a class="btn btn-quiet" href="./index.html?chat=${encodeURIComponent(session.id)}">${icon('chat',{size:'small'})} 返回关联对话</a>`:''}
              </div>
            </section>
            <section class="aside-card">
              <h3>交付建议</h3>
              <p class="source-note">客户版报告建议补充基准样本、质量门槛、实际单价与 A/B 实验数据。MD 适合二次编辑，PDF 适合阅读与转发。</p>
            </section>
          </aside>
        </div>
      </div>
    </section>`;
}
export function initReportDetailPage() {
  const id=getSearchParams().get('id');
  headerActions('<a class="btn" href="./reports.html">全部报告</a>');
  let stamp=null;
  let loaded=false;
  let renderRevision=0;
  const localizedReports=new Map();
  const render=async()=>{
    const report=id?getReport(id):null;
    if(!report||(report.report_summary&&loaded)){
      if(stamp!==null&&!report?.report_summary)return;
      const message=!loaded?'正在读取任务记录…':getJournalStatus()==='unsynced'?'暂时无法读取报告，请重试。':'未找到这份报告';
      document.getElementById('page-view').innerHTML=`<section class="reports-page"><div class="reports-container"><div class="empty-report"><h2>${message}</h2>${loaded?'<button class="btn" data-report-retry type="button">重新读取</button>':''}<a class="btn" href="./reports.html">全部报告</a></div></div></section>`;
      document.querySelector('[data-report-retry]')?.addEventListener('click',()=>void refresh());
      return;
    }
    const language=getLanguage(),version=reportDisplayVersion(report)+'|'+language;
    if(stamp===version)return;
    stamp=version;
    const revision=++renderRevision;
    const offset=document.querySelector('.reports-page')?.scrollTop||0;
    if(!reportAvailabilityHtml(report)){
      const key=report.id+'|'+version;
      document.getElementById('page-view').innerHTML=`<section class="reports-page"><div class="reports-container"><p role="status">${language==='en'?'Preparing the report in English…':'正在准备中文报告…'}</p></div></section>`;
      try{
        if(!localizedReports.has(key))localizedReports.set(key,prepareReportLanguage(report,language));
        const localized=await localizedReports.get(key);
        if(revision!==renderRevision||getLanguage()!==language)return;
        renderDetail(localized);
        bindReportDownloads(document.getElementById('page-view'),()=>getReport(id));
      }catch{
        localizedReports.delete(key);
        if(revision!==renderRevision||getLanguage()!==language)return;
        document.getElementById('page-view').innerHTML=`<section class="reports-page"><div class="reports-container"><p role="alert">${escapeHtml(reportLanguageError(language))}</p><button class="btn" data-language-retry type="button">${language==='en'?'Retry':'重试'}</button></div></section>`;
        document.querySelector('[data-language-retry]')?.addEventListener('click',()=>{stamp=null;void render();});
      }
    }else renderDetail(report);
    renderSidebarHistory('report-detail');
    document.querySelector('.reports-page').scrollTop=offset;
  };
  render();
  const refresh=async()=>{if(id)await syncReportsFromServer({reportId:id});loaded=true;render();};
  void refresh();
  window.addEventListener('storage',()=>{invalidateStoreCache();void refresh();});
  window.addEventListener('smartspace:records',render);
  window.addEventListener('smarttoken:languagechange',()=>{stamp=null;render();});
  window.addEventListener('focus',()=>void refresh());
  setInterval(()=>{const report=getReport(id);if(!document.hidden&&(!report||report.report_summary||report.request?.status==='analyzing'))void refresh();},3000);
}
