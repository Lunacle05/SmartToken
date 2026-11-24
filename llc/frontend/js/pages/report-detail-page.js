/* Report detail / download screen — report.html */
import { icon } from '../core/icons.js';
import { getReport, getSession } from '../core/store.js';
import { formatDate, escapeHtml, metricPercent, formatNumber, getSearchParams } from '../core/utils.js';
import { headerActions, renderSidebarHistory } from '../components/shell.js';
import { bindReportDownloads } from '../components/report-actions.js';

function getSourceMeta(report) {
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

function renderDetail(report) {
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
            <section class="report-section"><div class="section-label">05 / METHODOLOGY</div><h2>方法与数据说明</h2><p>${escapeHtml(report.methodology||'请核对所有实际统计结果。')}</p></section>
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
  const report=id?getReport(id):null;
  headerActions(`
    <a class="btn" href="./reports.html">${icon('report',{size:'small'})}<span class="optional-label">全部报告</span></a>
    ${report?`<button class="btn btn-primary" type="button" data-download="pdf">${icon('download',{size:'small'})} <span class="optional-label">下载 PDF</span></button>`:''}
  `);
  const root=document.getElementById('page-view');
  if(!report) {
    root.innerHTML='<section class="reports-page"><div class="reports-container"><div class="card empty-report"><h2>未找到这份报告</h2><p>报告可能已被删除，或链接中的 ID 不正确。</p><a class="btn btn-primary" href="./reports.html">返回报告中心</a></div></div></section>';
    return;
  }
  renderDetail(report);
  bindReportDownloads(document,()=>report);
  renderSidebarHistory('report-detail');
}
