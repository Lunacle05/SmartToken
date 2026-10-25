/* SmartSpace conversation page — index.html */
import { CONFIG } from '../config.js';
import { icon } from '../core/icons.js';
import { getSearchParams } from '../core/utils.js';
import { safeInlineMarkdown } from '../core/markdown.js';
import {
  getActiveSession, getSession, getReportForSession, setActiveSession,
  createSession, appendMessage, upsertReport
} from '../core/store.js';
import { requestAssistantReply } from '../services/chat-service.js';
import { generateReport } from '../services/report-service.js';
import { headerActions, showToast, renderSidebarHistory } from '../components/shell.js';

const QUICK_STARTS = [
  {
    title:'优化客服回答',
    subtitle:'缩短回复，同时保留解决问题的能力',
    prompt:'我们有一个 AI 客服机器人，回复太长导致 token 成本很高。请在满意度不下降的前提下，给出可实施的优化建议。'
  },
  {
    title:'分析模型成本',
    subtitle:'从输入、输出和上下文寻找优化空间',
    prompt:'请帮我制定一个 LLM token 成本诊断方案，包含需要采集的数据、评估口径以及降本优先级。'
  },
  {
    title:'整理交付报告',
    subtitle:'把方案整理成可以交给客户的报告',
    prompt:'请帮我规划一份面向企业客户的 LLM token 优化交付报告，需要覆盖回答质量、成本指标和实施计划。'
  }
];

let busy = false;
let controller = null;
let activeId = null;

function buildMessage(message) {
  const row=document.createElement('div');
  if (message.role === 'user') {
    row.className='message message-user';
    const bubble=document.createElement('div');
    bubble.className='user-bubble';
    bubble.textContent=message.content;
    row.append(bubble);
    return row;
  }
  row.className='message message-assistant';
  row.innerHTML=`
    <div class="assistant-avatar"><img src="./assets/smartspace-mark.png" alt="" /></div>
    <div class="assistant-content">
      <div class="assistant-name">SmartSpace</div>
      <div class="assistant-text"></div>
      <div class="assistant-controls">
        <button class="btn copy-reply" type="button">${icon('copy',{size:'small'})} 复制内容</button>
        <a class="btn cta-inline" href="./pipeline.html?chat=${encodeURIComponent(activeId)}">${icon('chart',{size:'small'})} 任务与 Token 分析</a>
        <button class="btn cta-inline create-report-inline" type="button">${icon('report',{size:'small'})} 生成优化报告</button>
      </div>
    </div>`;
  row.querySelector('.assistant-text').innerHTML=safeInlineMarkdown(message.content);
  row.querySelector('.copy-reply').addEventListener('click',async () => {
    try { await navigator.clipboard.writeText(message.content); showToast('内容已复制'); }
    catch { showToast('复制失败，请手动选中内容'); }
  });
  row.querySelector('.create-report-inline').addEventListener('click',onCreateReport);
  return row;
}

function setComposerState() {
  const input=document.getElementById('chat-input');
  const btn=document.getElementById('send-btn');
  if (!input || !btn) return;
  input.disabled=busy;
  btn.innerHTML=busy?icon('stop'):icon('arrowUp');
  btn.disabled=!busy && !input.value.trim();
  btn.setAttribute('aria-label',busy?'停止生成':'发送消息');
}

function resizeComposer() {
  const input=document.getElementById('chat-input');
  input.style.height='auto';
  input.style.height=Math.min(input.scrollHeight,180)+'px';
}

function renderChat() {
  const session=getSession(activeId);
  const scroller=document.getElementById('chat-scroller');
  const welcome=document.getElementById('chat-welcome');
  const thread=document.getElementById('chat-thread');
  const title=document.getElementById('thread-title');
  const hasMessages=!!session?.messages.length;
  welcome.hidden=hasMessages;
  thread.hidden=!hasMessages;
  scroller.classList.toggle('empty',!hasMessages);
  title.textContent=session?.title || '当前对话';

  const messagesNode=document.getElementById('messages');
  messagesNode.replaceChildren();
  for(const message of session?.messages||[]) messagesNode.append(buildMessage(message));
  if(busy) {
    const typing=document.createElement('div');
    typing.className='message message-assistant';
    typing.innerHTML='<div class="assistant-avatar"><img src="./assets/smartspace-mark.png" alt="" /></div><div class="assistant-content"><div class="assistant-name">SmartSpace</div><div class="typing" aria-label="正在生成回复"><span></span><span></span><span></span></div></div>';
    messagesNode.append(typing);
  }
  const prior=document.getElementById('prior-report');
  const report=getReportForSession(activeId);
  prior.hidden=!report || !hasMessages;
  if(report) {
    prior.querySelector('.open-existing').href=`./report.html?id=${encodeURIComponent(report.id)}`;
  }
  const gen=document.getElementById('generate-report');
  gen.disabled=busy || !hasMessages;
  setComposerState();
  renderSidebarHistory('chat');
  requestAnimationFrame(() => { scroller.scrollTop=scroller.scrollHeight; });
}

async function onSend(prompt) {
  if(busy) { controller?.abort(); return; }
  const input=document.getElementById('chat-input');
  const content=String(typeof prompt==='string'?prompt:input.value).trim();
  if(!content) return;
  appendMessage(activeId,'user',content);
  input.value='';
  resizeComposer();
  busy=true;
  controller=new AbortController();
  setComposerState();
  renderChat();
  try {
    const session=getSession(activeId);
    const answer=await requestAssistantReply(session,{signal:controller.signal});
    appendMessage(activeId,'assistant',answer);
  } catch(error) {
    if(error.name==='AbortError') showToast('已停止生成');
    else {
      console.error(error);
      showToast(error.message || '发送失败，请稍后再试');
    }
  } finally {
    busy=false;
    controller=null;
    renderChat();
    input.focus({preventScroll:true});
  }
}

async function onCreateReport() {
  if(busy) { showToast('请先完成当前回复'); return; }
  const session=getSession(activeId);
  if(!session?.messages.length) { showToast('请先进行对话'); return; }
  const btn=document.getElementById('generate-report');
  btn.disabled=true;
  btn.innerHTML=`${icon('refresh',{size:'small'})} 正在整理…`;
  try {
    const report=await generateReport(session);
    upsertReport(report);
    showToast('已生成报告');
    window.location.href=`./report.html?id=${encodeURIComponent(report.id)}`;
  } catch(error) {
    console.error(error);
    showToast(error.message || '报告生成失败');
    btn.disabled=false;
    btn.innerHTML=`${icon('report',{size:'small'})} 生成优化报告`;
  }
}

export function initChatPage() {
  const requestedId=getSearchParams().get('chat');
  if(requestedId && getSession(requestedId)) setActiveSession(requestedId);
  let session=getActiveSession();
  if(!session) session=createSession();
  activeId=session.id;
  headerActions(`
    <span class="badge">${CONFIG.LLM_DEMO_MODE?'演示模式':'本地 Qwen3'}</span>
    <a class="btn" href="./pipeline.html?chat=${encodeURIComponent(activeId)}">${icon('chart',{size:'small'})} <span class="optional-label">任务分析</span></a>
    <button id="generate-report" class="btn btn-primary" type="button">${icon('report',{size:'small'})} <span class="optional-label">生成优化报告</span></button>
  `);
  const view=document.getElementById('page-view');
  view.innerHTML=`
    <div class="chat-page">
      <div class="chat-scroller" id="chat-scroller">
        <section class="welcome" id="chat-welcome" aria-label="欢迎页面">
          <div class="welcome-mark"><img src="./assets/smartspace-mark.png" alt="SmartSpace" /></div>
          <div class="eyebrow" style="margin-bottom:16px">QUALITY FIRST · TOKEN SMART</div>
          <h1><span class="intro-line">让每一次好回答，</span><span class="intro-line">都更高效。</span></h1>
          <p>对话理解需求，模型分析成本与质量。SmartSpace 将复杂的优化策略整理为可执行、可下载的报告。</p>
          <div class="suggestions" id="suggestions"></div>
        </section>
        <section class="chat-thread" id="chat-thread" hidden>
          <div class="thread-heading"><div><h2 id="thread-title">当前会话</h2><p>在这里明确问题，生成报告后可进一步下载交付。</p></div></div>
          <div id="messages" aria-live="polite"></div>
          <div class="report-ready-inline" id="prior-report" hidden>
            <div><strong>该会话已有可查看的优化报告</strong><p>包括建议清单、行动路径与 MD / PDF 下载。</p></div>
            <a class="btn btn-primary open-existing" href="./reports.html">${icon('arrow')} 查看报告</a>
          </div>
        </section>
      </div>
      <div class="composer-region">
        <div class="composer">
          <label class="sr-only" for="chat-input">输入你的问题</label>
          <textarea id="chat-input" rows="2" placeholder="描述你的模型场景、回答质量要求，或需要优化的 token 成本…"></textarea>
          <div class="composer-meta">
            <small>● &nbsp; ${CONFIG.LLM_DEMO_MODE?'演示回复 · 尚未接入真实模型':'已连接本地 Qwen3'}</small>
            <div class="composer-actions"><small>Enter 发送 · Shift + Enter 换行</small><button type="button" class="send-button" id="send-btn" aria-label="发送消息" disabled>${icon('arrowUp')}</button></div>
          </div>
        </div>
        <p class="composer-note">SmartSpace 的演示建议不代表真实效果。请结合模型 usage 与质量评测数据验证。</p>
      </div>
    </div>`;

  const cards=document.getElementById('suggestions');
  QUICK_STARTS.forEach(item => {
    const btn=document.createElement('button');
    btn.type='button';btn.className='suggestion';
    const strong=document.createElement('strong');
    strong.textContent=item.title;
    const small=document.createElement('small');
    small.textContent=item.subtitle;
    btn.append(strong,small);
    btn.addEventListener('click',()=>onSend(item.prompt));
    cards.append(btn);
  });
  const input=document.getElementById('chat-input');
  input.addEventListener('input',() => {resizeComposer();setComposerState();});
  input.addEventListener('keydown',(e) => {
    if(e.key==='Enter' && !e.shiftKey && !e.isComposing && e.keyCode!==229) {
      e.preventDefault();onSend();
    }
  });
  document.getElementById('send-btn').addEventListener('click',()=>onSend());
  document.getElementById('generate-report').addEventListener('click',onCreateReport);
  renderChat();
  resizeComposer();
}
