/**
 * Site-wide layout. To add another page:
 *  1) create new .html with <div id="app"></div> and data-page
 *  2) add page label in pageNames below
 *  3) create js/pages/your-page.js and mount it in js/app.js
 */
import { icon } from '../core/icons.js';
import { getSessions, getReports, createSession, getActiveSession } from '../core/store.js';
import { escapeHtml } from '../core/utils.js';

const pageNames = { chat:'对话工作台',pipeline:'任务与 Token 分析',recommendations:'ML / DL 预测工作台',reports:'报告中心','report-detail':'报告详情' };
let toastTimer = null;

export function renderShell(page) {
  const recommendationOnly=page==='recommendations';
  document.getElementById('app').innerHTML = `
  <div class="app-shell" id="app-shell">
    <aside class="sidebar" id="sidebar" aria-label="主导航">
      <a class="logo-link" href="./index.html" aria-label="SmartToken 首页">
        <img class="logo-wordmark" src="./assets/smarttoken-wordmark.svg" alt="SmartToken" />
      </a>
      <div class="brand-caption">QUALITY FIRST. TOKEN SMART.</div>

      <div class="sidebar-main">
        <button class="btn btn-wide" id="new-chat" type="button">${icon('plus',{size:'small'})}<span>${recommendationOnly?'新建预测':'开启新对话'}</span></button>
        <div class="nav-kicker" style="margin-top:34px">工作区</div>
        <nav class="primary-nav" aria-label="产品功能">
          ${recommendationOnly?`<a class="nav-link active" href="./index.html">${icon('chart',{size:'small'})}<span>ML / DL 预测</span></a>`:`
          <a class="nav-link ${page==='chat'?'active':''}" href="./index.html">${icon('chat',{size:'small'})}<span>对话工作台</span></a>
          <a class="nav-link ${page==='pipeline'?'active':''}" href="./pipeline.html">${icon('chart',{size:'small'})}<span>任务与 Token 分析</span></a>
          <a class="nav-link ${['reports','report-detail'].includes(page)?'active':''}" href="./reports.html">${icon('report',{size:'small'})}<span>报告中心</span><span class="nav-count" id="report-count">0</span></a>`}
        </nav>
        ${recommendationOnly?'':`<div class="sidebar-divider"></div>
        <div class="nav-kicker">最近会话</div>
        <div class="sidebar-history" id="sidebar-history" aria-label="最近会话"></div>`}
      </div>
      <div class="sidebar-bottom">
        <div class="workspace-name">SmartToken Workspace</div>
        <div class="workspace-sub"><span class="tiny-dot"></span> ${recommendationOnly?'方案预测 · 不执行任务':'智能模型工作台'}</div>
      </div>
    </aside>
    <button class="mobile-overlay" id="mobile-overlay" aria-label="关闭侧栏" type="button"></button>
    <div class="main-shell">
      <header class="topbar">
        <div class="topbar-left">
          <button class="btn btn-quiet btn-icon mobile-menu" id="mobile-menu" aria-label="打开侧栏">${icon('menu')}</button>
          <div class="breadcrumbs"><span class="crumb-muted">SmartToken</span><span class="crumb-slash">/</span><span class="crumb-current">${pageNames[page] || '工作台'}</span></div>
        </div>
        <div class="topbar-actions" id="header-actions"></div>
      </header>
      <main class="page-view" id="page-view"></main>
    </div>
  </div>
  <div class="toast" role="status" aria-live="polite" id="toast"></div>`;

  renderSidebarHistory(page);
  document.getElementById('new-chat').addEventListener('click', () => {
    if(recommendationOnly){window.location.href='./index.html';return;}
    const session = createSession();
    window.location.href = `./index.html?chat=${encodeURIComponent(session.id)}`;
  });
  const appShell = document.getElementById('app-shell');
  document.getElementById('mobile-menu').addEventListener('click', () => appShell.classList.add('sidebar-open'));
  document.getElementById('mobile-overlay').addEventListener('click', () => appShell.classList.remove('sidebar-open'));
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') appShell.classList.remove('sidebar-open');
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      window.location.href = recommendationOnly?'./index.html':'./reports.html';
    }
  });
}
export function renderSidebarHistory(page) {
  const box = document.getElementById('sidebar-history');
  if (!box) return;
  const active = getActiveSession();
  const sessions = getSessions().slice(0, 12);
  box.innerHTML = '';
  for (const session of sessions) {
    const a = document.createElement('a');
    a.className = 'history-entry' + (page==='chat' && active?.id===session.id ? ' active' : '');
    a.href = `./index.html?chat=${encodeURIComponent(session.id)}`;
    a.innerHTML = `${icon('chat',{size:'small'})}<span class="history-title"></span>`;
    a.querySelector('.history-title').textContent = session.title || '新对话';
    box.append(a);
  }
  if (!sessions.length) box.innerHTML = '<div class="empty-msg">还没有对话</div>';
  const badge = document.getElementById('report-count');
  if (badge) badge.textContent = String(getReports().length);
}
export function headerActions(html) {
  const node = document.getElementById('header-actions');
  if (node) node.innerHTML = html;
}
export function showToast(message) {
  const node = document.getElementById('toast');
  if (!node) return;
  node.textContent = message;
  node.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => node.classList.remove('show'), 2400);
}
