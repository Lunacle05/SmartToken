/* Report center — reports.html */
import { icon } from '../core/icons.js';
import { getReports, getSession, getActiveSession, upsertReport } from '../core/store.js';
import { formatDate, metricPercent, escapeHtml } from '../core/utils.js';
import { generateReport } from '../services/report-service.js';
import { headerActions, showToast, renderSidebarHistory } from '../components/shell.js';

function reportCard(report) {
  const source = report.source === 'example' ? '演示样例' : report.source==='backend' ? '后台报告' : '对话生成';
  const badge = report.source === 'example' ? 'badge-warn' : report.source==='backend' ? 'badge-success' : '';
  const saving = metricPercent(report);
  const div=document.createElement('article');
  div.className='report-list-item';
  const session=getSession(report.sessionId);
  div.innerHTML=`
    <div style="min-width:0;flex:1">
      <h3 class="report-list-title">${escapeHtml(report.title)}</h3>
      <p class="report-list-desc">${escapeHtml(report.summary || '')}</p>
      <div class="report-list-meta">
        <span class="badge ${badge}">${source}</span>
        <span>${formatDate(report.createdAt)}</span>
        <span>来自：${escapeHtml(session?.title || report.scenario || '会话')}</span>
      </div>
    </div>
    <div class="report-list-right">
      <div class="report-list-saving">${saving===null?'—':saving+'%'}<small>Token 优化幅度${report.source==='example'?'（示例）':''}</small></div>
      <a class="btn btn-primary" href="./report.html?id=${encodeURIComponent(report.id)}">打开报告 ${icon('chevron',{size:'small'})}</a>
    </div>`;
  return div;
}
function renderList(filter='') {
  const root=document.getElementById('report-list');
  if(!root) return;
  const results=getReports().filter(r => `${r.title}\n${r.summary}\n${r.scenario}`.toLowerCase().includes(filter.toLowerCase()));
  root.replaceChildren();
  if(!results.length) {
    root.innerHTML='<div class="card empty-report"><h2>暂时没有匹配的报告</h2><p>从一次完整的对话开始，即可将分析整理成可下载的实施建议。</p><a class="btn btn-primary" href="./index.html">前往对话工作台</a></div>';
    return;
  }
  results.sort((a,b)=>new Date(b.createdAt)-new Date(a.createdAt)).forEach(r => root.append(reportCard(r)));
}
async function generateFromCurrent() {
  const session=getActiveSession();
  if(!session?.messages.length) { showToast('当前没有会话内容，请先回到聊天页'); return; }
  const btn=document.getElementById('generate-from-current');
  btn.disabled=true;btn.textContent='正在生成…';
  try {
    const report=await generateReport(session);
    upsertReport(report);
    window.location.href=`./report.html?id=${encodeURIComponent(report.id)}`;
  } catch (error) {
    console.error(error);showToast(error.message||'生成失败');btn.disabled=false;btn.textContent='从当前会话生成';
  }
}
export function initReportsPage() {
  headerActions(`
    <span class="badge">${getReports().length} 份报告</span>
    <a class="btn btn-primary" href="./index.html">${icon('plus',{size:'small'})} <span class="optional-label">新对话</span></a>
  `);
  const reports=getReports();
  const linked=new Set(reports.map(r=>r.sessionId)).size;
  const root=document.getElementById('page-view');
  root.innerHTML=`
  <section class="reports-page">
    <div class="reports-container">
      <div class="reports-page-title">
        <div><div class="eyebrow" style="margin-bottom:17px">REPORT CENTER</div><h1 class="page-heading">优化报告</h1>
          <p class="page-lead">把对话中分散的建议转化为结构化交付物。查看分析结论、实施清单与质量约束，并下载 MD / PDF。</p></div>
        <button class="btn btn-primary" type="button" id="generate-from-current">${icon('plus',{size:'small'})} 从当前会话生成</button>
      </div>
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-title">REPORTS CREATED</div><div class="kpi-value">${reports.length}</div><div class="kpi-sub">当前浏览器中保存的报告</div></div>
        <div class="kpi-card"><div class="kpi-title">LINKED CONVERSATIONS</div><div class="kpi-value">${linked}</div><div class="kpi-sub">已关联报告的对话数量</div></div>
        <div class="kpi-card"><div class="kpi-title">AVAILABLE EXPORTS</div><div class="kpi-value">2</div><div class="kpi-sub">Markdown + PDF，无需外部服务</div></div>
      </div>
      <div class="report-list-toolbar">
        <div><h2 class="section-title">全部报告</h2><p class="section-subtitle">演示报告会明确标注，正式指标应来自后台统计。</p></div>
        <label class="search-field">${icon('search',{size:'small'})}<input type="search" id="report-search" placeholder="搜索报告名称或场景" aria-label="搜索报告" /></label>
      </div>
      <div class="report-list" id="report-list"></div>
    </div>
  </section>`;
  renderList();
  document.getElementById('report-search').addEventListener('input',e=>renderList(e.target.value));
  document.getElementById('generate-from-current').addEventListener('click',generateFromCurrent);
  renderSidebarHistory('reports');
}
