/* SmartToken conversation page — index.html */
import { icon } from '../core/icons.js';
import { getSearchParams } from '../core/utils.js';
import { safeInlineMarkdown } from '../core/markdown.js';
import {
  getActiveSession, getSession, getReportForSession, setActiveSession,
  createSession, appendMessage, getWorkflow, updateWorkflow
} from '../core/store.js';
import { requestDemoPlan, mountDemoWorkbench, downloadDemo } from '/syh-assets/demo-workbench.js';
import { headerActions, showToast, renderSidebarHistory } from '../components/shell.js';

const QUICK_STARTS = [
  {
    title:'客服回答优化',
    subtitle:'回复模板、转交规则与验收用例',
    prompt:'请为校园二手书平台设计客服方案：规则为付款后48小时内发货，未发货可取消，已发货需联系人工。请给出回复模板、分流流程和验收用例。'
  },
  {
    title:'编程与复利计算',
    subtitle:'程序、逐年金额与计算检查',
    prompt:'请用Python编写复利计算程序，再计算本金2000、年利率5%、3年后的金额。'
  },
  {
    title:'销售数据分析',
    subtitle:'汇总、增长率与经营建议',
    prompt:'请分析季度销售额[120,150,180,210]，计算总额、平均值和首末增长率，并整理经营建议。'
  },
  {
    title:'数据清洗与排序',
    subtitle:'可运行代码、去重结果与校验',
    prompt:'请用Python将数据[8,3,8,1,5,3]去重并升序排序，再计算去重后的总和与平均值。'
  },
  {
    title:'盈亏平衡测算',
    subtitle:'成本模型、临界销量与利润',
    prompt:'请计算固定成本12000、单价80、单位变动成本30时的盈亏平衡销量，并计算销量300时的利润。'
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
      <div class="assistant-name">SmartToken</div>
      <div class="assistant-text"></div>
      <div class="assistant-controls">
        <button class="btn copy-reply" type="button">${icon('copy',{size:'small'})} 复制内容</button>
        <a class="btn cta-inline" href="./pipeline.html?chat=${encodeURIComponent(activeId)}">${icon('chart',{size:'small'})} 任务与 Token 分析</a>
        <button class="btn cta-inline create-report-inline" type="button">${icon('report',{size:'small'})} 下载任务数据</button>
      </div>
    </div>`;
  row.querySelector('.assistant-text').innerHTML=safeInlineMarkdown(message.content.replace('在每类最多三条路径中选择一条进行模拟。','在每类最多三条路径中选择一条查看结果。'));
  row.querySelector('.copy-reply').addEventListener('click',async () => {
    try { await navigator.clipboard.writeText(message.content); showToast('内容已复制'); }
    catch { showToast('复制失败，请手动选中内容'); }
  });
  row.querySelector('.create-report-inline').addEventListener('click',onCreateReport);
  const demoTurn=getWorkflow(activeId)?.demoTurns?.[message.id];
  if(demoTurn){
    const panel=document.createElement('div');row.querySelector('.assistant-content').append(panel);
    const owner=activeId;
    mountDemoWorkbench(panel,demoTurn.plan,{result:demoTurn.result,onResult:result=>{
      const wf=getWorkflow(owner)||{};
      updateWorkflow(owner,{demoTurns:{...wf.demoTurns,[message.id]:{...demoTurn,result}}});
    }});
  }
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
    typing.innerHTML='<div class="assistant-avatar"><img src="./assets/smartspace-mark.png" alt="" /></div><div class="assistant-content"><div class="assistant-name">SmartToken</div><div class="typing" aria-label="正在生成回复"><span></span><span></span><span></span></div></div>';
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
    const owner=activeId;
    const plan=await requestDemoPlan(content,{signal:controller.signal,
      budget:Number(document.getElementById('demo-budget').value),floor:Number(document.getElementById('demo-floor').value)});
    const message=appendMessage(owner,'assistant','已根据你的任务计算三类推荐。可以切换省钱、均衡、质量方向，在每类最多三条路径中选择一条查看结果。');
    const wf=getWorkflow(owner)||{};
    updateWorkflow(owner,{originalPrompt:content,demoTurns:{...wf.demoTurns,[message.id]:{plan,result:null}}});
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
  const turns=Object.values(getWorkflow(activeId)?.demoTurns||{});
  if(turns.length){downloadDemo(turns[turns.length-1]);showToast('已下载当前任务的方案与结果数据');return;}
  showToast('先在输入框发送一个任务，再下载任务数据');return;
}

export function initChatPage() {
  const requestedId=getSearchParams().get('chat');
  if(requestedId && getSession(requestedId)) setActiveSession(requestedId);
  let session=getActiveSession();
  if(!session) session=createSession();
  activeId=session.id;
  headerActions(`
    <span class="badge">SmartToken</span>
    <a class="btn" href="./real.html">四人 Real 执行</a>
    <a class="btn" href="./pipeline.html?chat=${encodeURIComponent(activeId)}">${icon('chart',{size:'small'})} <span class="optional-label">任务分析</span></a>
    <button id="generate-report" class="btn btn-primary" type="button">${icon('report',{size:'small'})} <span class="optional-label">下载任务数据</span></button>
  `);
  const view=document.getElementById('page-view');
  view.innerHTML=`
    <div class="chat-page">
      <div class="chat-scroller" id="chat-scroller">
        <section class="welcome" id="chat-welcome" aria-label="欢迎页面">
          <div class="welcome-mark"><img src="./assets/smartspace-mark.png" alt="SmartToken" /></div>
          <div class="eyebrow" style="margin-bottom:16px">QUALITY FIRST · TOKEN SMART</div>
          <h1><span class="intro-line">让每一次好回答，</span><span class="intro-line">都更高效。</span></h1>
          <p>输入任务，比较省钱、均衡、质量三类推荐，每类最多三条模型路径。选择路径后查看任务结果与费用对比。</p>
          <div class="suggestions" id="suggestions"></div>
        </section>
        <section class="chat-thread" id="chat-thread" hidden>
          <div class="thread-heading"><div><h2 id="thread-title">当前会话</h2><p>比较模型分工、费用和质量，选择适合你的任务路径。</p></div></div>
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
          <textarea id="chat-input" rows="2" placeholder="输入任务，例如：写 Python 复利程序，再计算本金100、利率10%、2期后的金额…"></textarea>
          <div style="display:flex;gap:14px;font-size:11px;margin:8px 5px"><label>预算 USD <input id="demo-budget" type="number" min="0" step="0.001" value="0.05" style="width:85px" /></label><label>质量门槛 <input id="demo-floor" type="number" min="0" max="1" step="0.05" value="0.5" style="width:65px" /></label></div>
          <div class="composer-meta">
            <small>● &nbsp; 智能任务路由</small>
            <div class="composer-actions"><small>Enter 发送 · Shift + Enter 换行</small><button type="button" class="send-button" id="send-btn" aria-label="发送消息" disabled>${icon('arrowUp')}</button></div>
          </div>
        </div>
        <p class="composer-note">选择适合你的任务路径。</p>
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
