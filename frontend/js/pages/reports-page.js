/** Continuously refreshed task history: no seeded demo cards. */
import {icon} from '../core/icons.js';
import {getReports,getSession,getActiveSession,getReportForSession,getJournalStatus,getJournalError,
  syncReportsFromServer,invalidateStoreCache} from '../core/store.js';
import {formatDate,escapeHtml} from '../core/utils.js';
import {displayCost} from '../core/cost-display.js';
import {materialDisplayCopy} from '../core/material-display.js';
import {headerActions,renderSidebarHistory} from '../components/shell.js';
const formal=r=>['analysis_preview','smarttoken_run'].includes(r.type);
const money=(n,route)=>displayCost(n,route);

function state(report) {
  const status=report.run?.status||report.request?.status;
  if(['failed','preview_changed'].includes(status))return ['执行未完成','badge-warn'];
  if(status==='cancelled')return ['已取消','badge-warn'];
  if(status==='preparing')return ['准备执行','badge-blue'];
  if(status==='analyzing')return ['分析中','badge-blue'];
  if(report.type==='smarttoken_run')return [status==='completed'?'已执行':'执行记录','badge-success'];
  return ['已分析','badge-blue'];
}
export function reportRecordCard(report) {
  report=materialDisplayCopy(report);
  const session=getSession(report.sessionId);
  const route=report.selection?.planned_route;
  const predicted=route?.steps?.reduce((n,s)=>n+(s.input_tokens_est||0)+(s.output_tokens_est||0),0);
  const [status,badge]=state(report);
  const div=document.createElement('article');
  div.className='report-list-item record-card';
  div.innerHTML=`<div class="record-main">
    <div class="record-head"><span class="badge ${badge}">${status}</span><span class="record-time">${formatDate(report.updatedAt||report.createdAt)}</span></div>
    <h3 class="report-list-title" data-i18n-skip>${escapeHtml(report.task_prompt||report.title||'任务')}</h3>
    <div class="record-facts">
      <span>${escapeHtml(report.selection?.label||'未选择策略')}</span>
      <span>${escapeHtml(route?.plan_type==='split'?'Split · '+route.steps.length+' 步':route?.plan_type==='direct'?'Direct':'未规划')}</span>
      <span>预计 ${predicted??'—'} Token</span>
      <span>${money(route?.estimated_total_cost_usd,route)}</span>
      ${report.run?.mode==='course_mock'?'<span>模拟执行</span>':''}
    </div>
    ${report.error||report.run?.error?`<p class="record-error">${escapeHtml(report.error||report.run?.error)}</p>`:''}
  </div><div class="record-links">
    <a class="btn btn-primary" href="./report.html?id=${encodeURIComponent(report.id)}">查看详情 ${icon('chevron',{size:'small'})}</a>
    ${session?`<a class="btn btn-quiet" href="./index.html?chat=${encodeURIComponent(session.id)}">返回任务</a>`:''}
  </div>`;
  return div;
}
function filteredRecords() {
  const filter=document.getElementById('report-search')?.value.toLowerCase()||'';
  const mode=document.getElementById('report-mode')?.value||'all';
  return getReports().filter(formal).filter(r=>{
    if(mode==='analysis'&&r.type!=='analysis_preview')return false;
    if(mode==='run'&&r.type!=='smarttoken_run')return false;
    return `${r.title}\n${r.summary}\n${r.task_prompt}\n${r.request?.request_id}`.toLowerCase().includes(filter);
  }).sort((a,b)=>Date.parse(b.updatedAt||b.createdAt)-Date.parse(a.updatedAt||a.createdAt));
}
function renderList(){
  const root=document.getElementById('report-list');if(!root)return;
  const records=filteredRecords();root.replaceChildren();
  if(!records.length){root.innerHTML='<div class="empty-report"><h2>暂无任务记录</h2><a class="btn btn-primary" href="./index.html">开始任务</a></div>';}
  else records.forEach(r=>root.append(reportRecordCard(r)));
  const all=getReports().filter(formal);
  const byId=id=>document.getElementById(id);
  if(byId('count-all'))byId('count-all').textContent=String(all.length);
  if(byId('count-run'))byId('count-run').textContent=String(all.filter(r=>r.type==='smarttoken_run').length);
  if(byId('count-usage'))byId('count-usage').textContent=String(all.filter(r=>r.run?.actual_usage_complete===true).length);
  if(byId('journal-state'))byId('journal-state').textContent=
    getJournalStatus()==='synced'?'已同步':getJournalStatus()==='unsynced'?
    `同步失败${getJournalError().match(/HTTP \d+/)?.[0]? ' · '+getJournalError().match(/HTTP \d+/)[0]:''}`:'本机记录';
  if(byId('header-report-count'))byId('header-report-count').textContent=String(all.length);
  renderSidebarHistory('reports');
}
export function initReportsPage(){
  headerActions(`<span class="badge"><span id="header-report-count">0</span> 条记录</span><a class="btn" href="./index.html">返回工作台</a>`);
  document.getElementById('page-view').innerHTML=`<section class="reports-page"><div class="reports-container">
    <div class="reports-page-title"><div><h1 class="page-heading">运行记录与报告</h1></div>
      <span class="badge" id="journal-state">本机记录</span></div>
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-title">全部任务记录</div><div class="kpi-value" id="count-all">0</div></div>
      <div class="kpi-card"><div class="kpi-title">执行记录</div><div class="kpi-value" id="count-run">0</div></div>
      <div class="kpi-card"><div class="kpi-title">实测用量完整</div><div class="kpi-value" id="count-usage">0</div></div>
    </div>
    <div class="report-list-toolbar"><h2 class="section-title">最近任务</h2>
      <div class="report-filters"><select class="input" id="report-mode" aria-label="按记录筛选">
        <option value="all">全部报告</option><option value="analysis">分析记录</option><option value="run">执行记录</option></select>
        <label class="search-field">${icon('search',{size:'small'})}<input type="search" id="report-search" placeholder="搜索任务" aria-label="搜索任务"></label></div>
    </div><div class="report-list" id="report-list"></div>
  </div></section>`;
  document.getElementById('report-search').addEventListener('input',renderList);
  document.getElementById('report-mode').addEventListener('change',renderList);
  renderList();
  const refresh=async()=>{await syncReportsFromServer({summaries:true});renderList();};
  void refresh();
  window.addEventListener('smartspace:records',renderList);
  window.addEventListener('smarttoken:languagechange',renderList);
  window.addEventListener('storage',e=>{if(e.key){invalidateStoreCache();void refresh();}});
  window.addEventListener('focus',()=>void refresh());
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)void refresh();});
  setInterval(()=>{if(!document.hidden)void refresh();},3000);
}
