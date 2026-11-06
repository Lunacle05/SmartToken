/* Dedicated ML -> DL analysis workbench; pipeline.html */
import {CONFIG} from '../config.js';
import {icon} from '../core/icons.js';
import {escapeHtml, getSearchParams, formatNumber} from '../core/utils.js';
import {
  getActiveSession,getSession,setActiveSession,getWorkflow,updateWorkflow,
  getReports,upsertReport
} from '../core/store.js';
import {inspectTaskPlans,assertTaskPlans,assertPredictionEnvelope} from '../core/workflow-validation.js';
import {requestTaskPlans} from '../services/ml-plan-service.js';
import {requestTokenPredictions,getModelPool} from '../services/dl-prediction-service.js';
import {beginExecution,getExecution} from '../services/execution-service.js';
import {renderDagView} from '../components/dag-view.js';
import {appendPlanHistory,getPlanHistory,selectPlanHistory} from '../services/history-service.js';
import {generateReport} from '../services/report-service.js';
import {downloadBlob} from '../services/download.js';
import {headerActions,renderSidebarHistory,showToast} from '../components/shell.js';

let sessionId=null;
let busy=false;
let models=null;
let executionPollTimer=null;
let selectedDagNodeId=null;
const $=(id)=>document.getElementById(id);
const workflow=()=>getWorkflow(sessionId)||{};
const session=()=>getSession(sessionId);

function selectedPlan() {
  const wf=workflow(),bundle=wf.planBundle;
  if(!bundle?.plans?.length)return null;
  return bundle.plans.find(p=>p.prompt_id===wf.selectedPromptId)||bundle.plans[0];
}
function currentBundle() {
  const wf=workflow(),p=selectedPlan();
  return p?{schema_version:'1.0',plans:[p]}:null;
}
function preserveDraft() {
  updateWorkflow(sessionId,{
    originalPrompt:$('original-prompt').value,
    material:$('supplementary-material').value
  });
}
function readyState(flag) {
  busy=flag;
  [
    'generate-plan','import-plan-button','import-pred-button','run-plan',
    'predict-button','btn-pred-example','refresh-run','generate-compiled-report','load-example'
  ].forEach(id=>{if($(id))$(id).disabled=flag;});
  if($('plan-id'))updateUiStatus();
}
function showIssue(text) {
  const target=$('validation-error');
  target.hidden=!text;
  target.textContent=text||'';
}
function makePromptId() {
  const wf=workflow();
  return wf.promptId||`P${sessionId.replace(/[^a-zA-Z0-9]/g,'').slice(0,14)}`;
}
function updateUiStatus() {
  const wf=workflow(),plan=selectedPlan(),pred=wf.predictions;
  $('plan-contract-status').textContent=plan?`已验证 · ${plan.subtasks.length} 个子任务`:'等待任务计划';
  $('prediction-status').textContent=pred?.estimates?.length
    ?`${pred.estimates.length} 条模型预测`:'等待 DL 接入';
  $('execution-status').textContent=wf.execution?.status||'未开始';
  $('plan-method').textContent=plan?.planning_method||'—';
  $('plan-id').textContent=plan?.prompt_id||'—';
  $('plan-steps').textContent=plan?String(plan.subtasks.length):'—';
  $('plan-original').textContent=plan?'完整保留':'—';
  $('btn-plan-export').disabled=!wf.planBundle;
  $('predict-button').disabled=busy||!plan;
  $('btn-pred-example').disabled=busy||!plan;
  $('run-plan').disabled=busy||CONFIG.EXECUTION_DEMO_MODE||!plan;
  $('refresh-run').disabled=busy||CONFIG.EXECUTION_DEMO_MODE||!wf.execution?.run_id;
  $('generate-compiled-report').disabled=busy||!session()?.messages.length;
  $('model-count').textContent=models?.models?.length ? String(models.models.length) : '待接入';
  $('plan-source').textContent=wf.planSource||'—';
}
function renderPlanHistory() {
  const select=$('plan-history');
  if(!select)return;
  const history=getPlanHistory(sessionId);
  const current=selectedPlan();
  select.innerHTML=history.length
    ? history.map(item=>`<option value="${escapeHtml(item.id)}">${escapeHtml(item.createdAt.slice(0,19).replace('T',' '))} · ${escapeHtml(item.promptId)}</option>`).join('')
    : '<option value="">暂无请求历史</option>';
  if(current) {
    const match=history.find(item=>item.bundle.plans.some(plan=>plan.prompt_id===current.prompt_id));
    if(match)select.value=match.id;
  }
}
function dagExecutionForNode(node) {
  const execution=workflow().execution;
  if(!execution)return '';
  if(node.id==='DIRECT')return execution.status||'';
  return execution.steps?.find(step=>step.step_id===node.id)?.status || execution.status || '';
}
function renderTaskDag() {
  const plan=selectedPlan(),container=$('task-dag'),detail=$('dag-detail');
  if(!container||!detail)return;
  const execution=workflow().execution;
  const rendered=renderDagView(container,plan,execution,{
    selectedId:selectedDagNodeId,
    onSelect(node){
      selectedDagNodeId=node.id;
      renderTaskDag();
    }
  });
  if(!rendered) {
    detail.replaceChildren();
    return;
  }
  const nodes=plan.subtasks.map(step=>({step,depth:0}));
  const selected=plan.subtasks.find(step=>step.step_id===selectedDagNodeId) || plan.subtasks[0];
  const contexts=selected.context_from?.map(context=>`${context.step_id}.${context.mode}`).join('、') || '无';
  const confidence=Object.entries(selected.dimension_confidence||{})
    .map(([key,value])=>`${escapeHtml(key)}: ${escapeHtml(String(value))}`).join(' · ') || '未提供';
  const inputRefs=[...(selected.input_refs||[]),...(selected.context_from||[]).map(context=>`${context.step_id}.output`)];
  if(!inputRefs.length)inputRefs.push('original_prompt');
  detail.innerHTML=`
    <div class="dag-detail-head"><strong>${escapeHtml(selected.step_id)}</strong><span>${escapeHtml(dagExecutionForNode({id:selected.step_id}))||'plan'}</span></div>
    <p>${escapeHtml(selected.prompt_template)}</p>
    <div class="dag-detail-grid">
      <div><span>dimensions</span><strong>${escapeHtml(selected.dimensions.join(', '))}</strong></div>
      <div><span>confidence</span><strong>${escapeHtml(confidence)}</strong></div>
      <div><span>depends_on</span><strong>${escapeHtml(selected.depends_on.join(', ')||'无')}</strong></div>
      <div><span>input_refs</span><strong>${escapeHtml([...new Set(inputRefs)].join(', '))}</strong></div>
      <div><span>context_from</span><strong>${escapeHtml(contexts)}</strong></div>
      <div><span>order</span><strong>${escapeHtml(String(selected.order))}</strong></div>
    </div>`;
  renderPlanHistory();
}
function renderTaskPlan() {
  const wf=workflow(),bundle=wf.planBundle,plan=selectedPlan();
  const place=$('subtask-list');
  place.replaceChildren();
  $('plan-selection').hidden=!(bundle?.plans?.length>1);
  if(bundle?.plans?.length>1) {
    const select=$('plan-select');
    select.innerHTML=bundle.plans.map(p=>
      `<option value="${escapeHtml(p.prompt_id)}">${escapeHtml(p.prompt_id)} · ${escapeHtml(p.original_prompt.slice(0,36))}</option>`
    ).join('');
    select.value=plan?.prompt_id;
  }
  if(!plan) {
    place.innerHTML='<div class="pipeline-empty">ML 暂无任务拆分结果。<br/>可以直接生成，也可以导入同学交付的 <code>task_plans.json</code>。</div>';
    updateUiStatus();
    return;
  }
  const method=plan.planning_method==='rules_ml'?'规则 / ML':'规划 LLM 辅助';
  const banner=document.createElement('div');
  banner.className='pipeline-note';
  banner.style.margin='0 0 13px';
  banner.textContent=`Prompt ID：${plan.prompt_id} · ${method} · 每步均包含完整的 prompt_template`;
  place.append(banner);
  plan.subtasks.forEach(step=>{
    const block=document.createElement('article');
    block.className='subtask-card';
    const contexts=step.context_from.map(c=>`${c.step_id}.${c.mode}`).join('、')||'无';
    block.innerHTML=`
      <div class="subtask-head"><strong>Step ${escapeHtml(step.order)} · ${escapeHtml(step.step_id)}</strong><span class="badge">可执行子任务</span></div>
      <div class="subtask-template">${escapeHtml(step.prompt_template)}</div>
      <div class="dimensions">${step.dimensions.map(d=>`<span class="dimension">${escapeHtml(d)}</span>`).join('')}</div>
      <div class="dependency-line"><strong>依赖 depends_on：</strong>${escapeHtml(step.depends_on.join('、')||'无')}</div>
      <div class="dependency-line"><strong>上下文 context_from：</strong>${escapeHtml(contexts)}</div>`;
    place.append(block);
  });
  updateUiStatus();
}
function renderPredictions() {
  const wf=workflow(),pred=wf.predictions,plan=selectedPlan(),container=$('prediction-output');
  container.replaceChildren();
  if(!plan) {
    container.innerHTML='<div class="pipeline-empty">先生成或导入 ML 任务计划，再调用 DL 预测。</div>';
    return;
  }
  if(!pred?.estimates?.length||pred.prompt_id!==plan.prompt_id) {
    container.innerHTML='<div class="pipeline-empty">还没有可显示的 DL Token 预测。<br/>支持调用预留 API，也可以先导入预测结果 JSON 进行联调。</div>';
    return;
  }
  const stepMap=new Map(plan.subtasks.map(s=>[s.step_id,s]));
  const wrapper=document.createElement('div');
  wrapper.className='pipeline-table-wrap';
  wrapper.innerHTML=`<table class="pipeline-table">
    <thead><tr><th>步骤</th><th>候选模型</th><th>预测输出</th><th>预计输入</th><th>阶段</th></tr></thead>
    <tbody>${pred.estimates.map(item=>{
      const dep=stepMap.get(item.step_id)?.depends_on?.length>0;
      const provisional=item.is_provisional===true||(dep&&item.phase==='pre_execution');
      return `<tr>
        <td class="mono">${escapeHtml(item.step_id)}</td>
        <td>${escapeHtml(item.model_id)}</td>
        <td class="mono">${formatNumber(item.predicted_output_tokens)}</td>
        <td class="mono">${formatNumber(item.estimated_input_tokens)}</td>
        <td>${item.phase==='post_dependency'?'上游真实输出已回填':'执行前预估'}${provisional?' · <span class="badge badge-warn">近似</span>':''}</td>
      </tr>`;
    }).join('')}</tbody>
  </table>`;
  container.append(wrapper);
  const note=document.createElement('p');
  note.className='pipeline-footnote';
  note.textContent= pred.source==='illustrative_sample_not_measured'
    ? '这是手动导入的示例预测数值，不是实际 DL 结果，也不能用作训练标签。'
    : pred.source==='not_connected'
    ? '等待后端 DL 预测服务。'
    : '预测值不等于真实 Token；有上下文依赖的任务，必须等待上游执行后重新分词计数。';
  container.append(note);
  if(pred.notes){
    const p=document.createElement('p');
    p.className='pipeline-footnote';
    p.textContent=pred.notes;
    container.append(p);
  }
}
function renderExecution() {
  const result=workflow().execution;
  const container=$('execution-output');
  container.replaceChildren();
  if(!result) {
    container.innerHTML='<div class="pipeline-empty">尚未执行子任务。真实执行由后台模块完成，前端只查询状态和用量。</div>';
    return;
  }
  const line=document.createElement('p');
  line.className='pipeline-footnote';
  line.textContent=`执行编号：${result.run_id||'—'} · 状态：${result.status||'unknown'} · 来源：${result.source||'backend'}`;
  container.append(line);
  for(const step of result.steps||[]) {
    const row=document.createElement('div');
    row.className='pipeline-runstep';
    const detail=document.createElement('div');
    detail.innerHTML=`<span>${escapeHtml(step.step_id||'—')} · ${escapeHtml(step.status||'pending')}
      <br/>实际输入：${formatNumber(step.actual_input_tokens)} / 实际输出：${formatNumber(step.actual_output_tokens)}</span>`;
    if(step.output||step.error) {
      const output=document.createElement('div');
      output.className='pipeline-runstep-output';
      output.textContent=step.output||step.error;
      detail.append(output);
    }
    const model=document.createElement('strong');
    model.textContent=step.model_id||'待选择';
    row.append(detail,model);
    container.append(row);
  }
  if(result.planning_usage) {
    const note=document.createElement('p');
    note.className='pipeline-footnote';
    note.textContent='附：规划 LLM 的实际用量已作为独立成本项返回。';
    container.append(note);
  }
}
function refreshAll() {
  renderTaskPlan();renderTaskDag();renderPredictions();renderExecution();updateUiStatus();
}
async function handlePlan() {
  preserveDraft();
  const text=$('original-prompt').value,material=$('supplementary-material').value;
  if(!text.trim()) {showToast('请输入完整 Prompt');return;}
  readyState(true);showIssue('');
  try {
    const bundle=await requestTaskPlans({promptId:makePromptId(),originalPrompt:text,material});
    const first=bundle.plans[0];
    appendPlanHistory(sessionId,bundle,CONFIG.DEMO_MODE?'demo rule plan':'ML backend');
    updateWorkflow(sessionId,{
      promptId:first.prompt_id,selectedPromptId:first.prompt_id,
      originalPrompt:text,material,planBundle:bundle,predictions:null,execution:null,
      planSource:CONFIG.DEMO_MODE?'本地规则演示':'ML 后端返回'
    });
    refreshAll();
    showToast('已获取并验证 task_plans.json');
  } catch(err) {
    showIssue(err.message);showToast('ML 计划生成失败');
  } finally {readyState(false);updateUiStatus();}
}
async function readJsonFile(file) {
  if(!file)return null;
  if(file.size>1024*1024)throw new Error('JSON 文件超过 1 MB，请改由后端上传并引用');
  try{return JSON.parse(await file.text());}
  catch{throw new Error('文件不是有效的 UTF-8 JSON');}
}
async function importTaskBundle(file) {
  if(!file)return;
  readyState(true);showIssue('');
  try {
    const bundle=assertTaskPlans(await readJsonFile(file));
    const plan=bundle.plans[0];
    appendPlanHistory(sessionId,bundle,'JSON import');
    updateWorkflow(sessionId,{
      promptId:plan.prompt_id,selectedPromptId:plan.prompt_id,
      originalPrompt:plan.original_prompt,
      material:'',planBundle:bundle,predictions:null,execution:null,
      planSource:'ML JSON 文件导入'
    });
    $('original-prompt').value=plan.original_prompt;
    $('supplementary-material').value='';
    refreshAll();
    showToast(`导入成功，已验证 ${bundle.plans.length} 个计划`);
  } catch(err) {showIssue(err.message);showToast('导入失败，文件不符合约定');}
  finally {readyState(false);$('import-plan-file').value='';}
}
async function loadExample() {
  readyState(true);showIssue('');
  try {
    const res=await fetch('./samples/task_plans.json');
    if(!res.ok) throw new Error('找不到 samples/task_plans.json');
    const bundle=assertTaskPlans(await res.json());
    const p=bundle.plans[0];
    appendPlanHistory(sessionId,bundle,'sample fixture');
    updateWorkflow(sessionId,{
      promptId:p.prompt_id,selectedPromptId:p.prompt_id,
      originalPrompt:p.original_prompt,material:'',planBundle:bundle,
      predictions:null,execution:null,planSource:'协议中的示例'
    });
    $('original-prompt').value=p.original_prompt;
    $('supplementary-material').value='';
    refreshAll();showToast('已加载 ML→DL 约定原始示例');
  }catch(err){showIssue(err.message);}
  finally{readyState(false);}
}
function downloadTaskPlans() {
  const bundle=workflow().planBundle;
  if(!bundle)return showToast('请先生成计划');
  downloadBlob(
    new Blob(['\uFEFF',JSON.stringify(bundle,null,2),'\n'],{type:'application/json;charset=utf-8'}),
    'task_plans.json'
  );
  showToast('已下载符合 v1.0 约定的 task_plans.json');
}
async function predict() {
  const bundle=currentBundle();
  if(!bundle)return showToast('需要先生成 ML 任务计划');
  readyState(true);showIssue('');
  try {
    const envelope=await requestTokenPredictions(bundle);
    updateWorkflow(sessionId,{predictions:envelope,execution:null});
    refreshAll();
    showToast(envelope.estimates.length?'已加载预测结果':'DL 未接入：已显示接口占位状态');
  } catch(err) {showIssue(err.message);showToast('DL 预测未完成');}
  finally{readyState(false);updateUiStatus();}
}
async function importPredictions(file) {
  if(!file)return;
  readyState(true);showIssue('');
  try {
    const plan=selectedPlan();
    if(!plan)throw new Error('请先导入或生成任务计划');
    const envelope=assertPredictionEnvelope(await readJsonFile(file),plan);
    updateWorkflow(sessionId,{predictions:envelope,execution:null});
    renderPredictions();updateUiStatus();
    showToast('预测 JSON 已导入（不会视为真实 Token 消耗）');
  } catch(err) {showIssue(err.message);showToast('预测文件导入失败');}
  finally{readyState(false);$('import-pred-file').value='';}
}
async function loadPredictionExample() {
  const plan=selectedPlan();
  if(!plan||plan.prompt_id!=='P001') {
    showToast('示例预测仅适用于协议中的 P001 计划；请先加载协议示例');
    return;
  }
  readyState(true);showIssue('');
  try {
    const res=await fetch('./samples/token_predictions.frontend_example.json');
    if(!res.ok) throw new Error('无法加载预测示例');
    const data=assertPredictionEnvelope(await res.json(),plan);
    updateWorkflow(sessionId,{predictions:data,execution:null});
    renderPredictions();updateUiStatus();
    showToast('已加载示例预测（仅供联调，非真实数据）');
  }catch(err){showIssue(err.message);}
  finally{readyState(false);}
}
async function loadModels() {
  if(CONFIG.EXECUTION_DEMO_MODE) {models={models:[]};updateUiStatus();return;}
  try {models=await getModelPool();updateUiStatus();}
  catch (err) {showIssue('候选模型池：'+err.message);}
}
async function runPlan() {
  if(CONFIG.EXECUTION_DEMO_MODE)return showToast('执行模块当前处于演示模式');
  const bundle=currentBundle(),pred=workflow().predictions;
  if(!bundle)return showToast('请先生成或导入任务计划');
  readyState(true);showIssue('');
  try{
    const started=await beginExecution(bundle,pred);
    updateWorkflow(sessionId,{execution:{run_id:started.run_id,status:started.status||'queued',
      steps:started.steps||[],source:'backend'}});
    refreshAll();scheduleExecutionPoll();showToast('已向本地 Qwen3 提交计划');
  }catch(err){showIssue(err.message);}
  finally{readyState(false);updateUiStatus();}
}
function scheduleExecutionPoll() {
  clearTimeout(executionPollTimer);
  if(!['queued','running'].includes(workflow().execution?.status))return;
  executionPollTimer=setTimeout(()=>{void refreshExecution({quiet:true});},2500);
}
async function refreshExecution({quiet=false}={}) {
  const run=workflow().execution?.run_id;
  if(!run)return;
  if(!quiet)readyState(true);
  try {
    const result=await getExecution(run);
    const patch={execution:result};
    // Executor may include a re-estimation after actual upstream outputs.
    // It must already be counted with the DOWNSTREAM chosen model tokenizer.
    const revised=result.updated_predictions || result.predictions;
    if(revised&&selectedPlan()) patch.predictions=assertPredictionEnvelope(revised,selectedPlan());
    updateWorkflow(sessionId,patch);
    refreshAll();
    if(!quiet||['completed','failed'].includes(result.status))showToast('已更新执行状态');
    scheduleExecutionPoll();
  }catch(err){showIssue(err.message);clearTimeout(executionPollTimer);}
  finally{if(!quiet)readyState(false);updateUiStatus();}
}
async function compileReport() {
  const chat=session();
  if(!chat?.messages.length)return showToast('当前会话无聊天内容，需先完成聊天');
  readyState(true);showIssue('');
  try {
    const report=await generateReport(chat);
    upsertReport(report);
    window.location.href=`./report.html?id=${encodeURIComponent(report.id)}`;
  }catch(err){showIssue(err.message);showToast('报告生成失败');}
  finally{readyState(false);}
}
export function initPipelinePage() {
  const chatId=getSearchParams().get('chat');
  if(chatId&&getSession(chatId))setActiveSession(chatId);
  const current=getActiveSession();
  if(!current) {
    document.getElementById('page-view').innerHTML='<div class="empty-msg">还没有可关联的会话，请先返回聊天页。</div>';
    return;
  }
  sessionId=current.id;
  const wf=workflow();
  const lastUser=[...current.messages].reverse().find(m=>m.role==='user');
  const draft=wf.originalPrompt??lastUser?.content??'';
  const material=wf.material||'';
  headerActions(`
    <span class="badge">${CONFIG.DEMO_MODE?'ML/DL 演示 · Qwen3 执行':'API 模式'}</span>
    <a class="btn" href="./index.html?chat=${encodeURIComponent(current.id)}">${icon('chat',{size:'small'})}<span class="optional-label">返回会话</span></a>
  `);
  const view=document.getElementById('page-view');
  view.innerHTML=`
  <section class="pipeline-page">
    <div class="pipeline-container">
      <div class="pipeline-hero">
        <div><div class="eyebrow">ML × DL INTEGRATION</div>
          <h1>任务拆分与 Token 分析</h1>
          <p>前端接收完整 Prompt，ML 输出可执行子任务，DL 按候选模型预测 Token。执行后的真实用量与优化建议再汇总进入报告。</p></div>
        <div class="pipeline-badges"><span class="badge">task_plans.json v1.0</span><span class="badge">接口待联调</span></div>
      </div>
      <div class="pipeline-flow">
        <span class="current">01 · 原始 Prompt</span><i>→</i><span>02 · ML 任务计划</span><i>→</i>
        <span>03 · DL Token 预测</span><i>→</i><span>04 · 执行回传</span><i>→</i><span>05 · 报告</span>
      </div>
      <div class="pipeline-alert">
        ${icon('info',{size:'small'})}<span><strong>数据边界：</strong>task_plans.json 是同学明确约定的内部文件；页面中的 HTTP 路径和 DL 返回结构是 SmartSpace 建议的前端适配层。预测 Token 不等于实际 Token；规划 LLM 的用量也需单独统计。</span>
      </div>
      <div class="pipeline-layout">
        <div class="pipeline-stack">
          <section class="pipeline-panel">
            <div class="pipeline-panel-head">
              <div><h2>01 · 任务输入</h2><p>请提交完整指令，而不只是关键词或能力标签。</p></div>
              <span class="badge">来自聊天 / 手动输入</span>
            </div>
            <div class="pipeline-field">
              <label for="original-prompt">完整原始 Prompt</label>
              <textarea class="pipeline-textarea" id="original-prompt" placeholder="请输入完整用户需求、事实、语言和格式约束…">${escapeHtml(draft)}</textarea>
              <p class="field-hint">原文会保存在 plan.original_prompt，后续可以回到聊天工作台修改需求。</p>
            </div>
            <details class="pipeline-advanced">
              <summary>附加长资料 / 文件内容（可选）</summary>
              <div class="pipeline-field">
                <label for="supplementary-material">资料原文</label>
                <textarea class="pipeline-textarea" style="min-height:82px" id="supplementary-material" placeholder="粘贴将实际发送给执行模型的内容，不能只写文件名…">${escapeHtml(material)}</textarea>
                <p class="field-hint">会以 input_refs 中的 content 一并提交。正式文件上传需后端提供安全存储与可读取引用。</p>
              </div>
            </details>
            <div class="pipeline-actions">
              <button type="button" class="btn btn-primary" id="generate-plan">${icon('spark',{size:'small'})} 请求 ML 任务计划</button>
              <button type="button" class="btn" id="load-example">载入协议示例</button>
              <button type="button" class="btn btn-quiet" id="from-chat">从当前会话重新带入</button>
            </div>
            <div class="pipeline-dropzone">
              <input type="file" id="import-plan-file" accept=".json,application/json" />
              <label class="btn btn-soft" for="import-plan-file" id="import-plan-button">${icon('file',{size:'small'})} 导入 task_plans.json</label>
              <p>支持 ML 同学直接交付 JSON 文件，无需先部署 HTTP 接口。</p>
            </div>
          </section>

          <section class="pipeline-panel">
            <div class="pipeline-panel-head">
              <div><h2>02 · ML 子任务计划</h2><p>每一步必须有完整 prompt_template、能力维度及依赖。</p></div>
              <button type="button" class="btn" id="btn-plan-export" disabled>${icon('download',{size:'small'})} 下载 JSON</button>
            </div>
            <div id="plan-selection" hidden style="margin-bottom:13px">
              <label for="plan-select" class="text-small muted">多计划文件：选择当前查看的 Prompt</label>
              <select class="input" style="width:100%;margin-top:8px" id="plan-select"></select>
            </div>
            <div class="dag-panel">
              <div class="dag-toolbar">
                <div><strong>DAG 依赖图</strong><span>点击节点查看完整字段</span></div>
                <select class="input" id="plan-history" aria-label="请求历史"></select>
              </div>
              <div id="task-dag"></div>
              <div id="dag-detail" class="dag-detail"></div>
            </div>
            <div class="subtask-list" id="subtask-list"></div>
            <div class="light-divider" style="margin:18px 0 9px"></div>
            <div class="pipeline-keyline"><span>协议版本</span><strong>1.0</strong></div>
            <div class="pipeline-keyline"><span>Prompt ID</span><strong class="mono" id="plan-id">—</strong></div>
            <div class="pipeline-keyline"><span>生成方法</span><strong class="mono" id="plan-method">—</strong></div>
            <div class="pipeline-keyline"><span>子任务数</span><strong id="plan-steps">—</strong></div>
            <div class="pipeline-keyline"><span>原始 Prompt</span><strong id="plan-original">—</strong></div>
            <div class="pipeline-keyline"><span>数据来源</span><strong id="plan-source">—</strong></div>
          </section>
        </div>
        <div class="pipeline-stack">
          <section class="pipeline-panel">
            <div class="pipeline-panel-head">
              <div><h2>03 · DL Token 预测</h2><p>候选模型、Tokenizer、生成设置均由后台模型池提供。</p></div>
              <span class="badge" id="model-count">待接入</span>
            </div>
            <div class="pipeline-actions" style="margin-bottom:14px">
              <button class="btn btn-primary" type="button" id="predict-button" disabled>${icon('chart',{size:'small'})} 请求 DL 预测</button>
              <button class="btn btn-quiet" id="btn-pred-example">载入预测示例</button>
            </div>
            <div id="prediction-output"></div>
            <div class="pipeline-dropzone">
              <input type="file" id="import-pred-file" accept=".json,application/json" />
              <label class="btn btn-soft" for="import-pred-file" id="import-pred-button">${icon('file',{size:'small'})} 导入预测 JSON</label>
              <p>预测返回结构是 SmartSpace 的建议，需要与 DL 同学确认。</p>
            </div>
          </section>
          <section class="pipeline-panel">
            <div class="pipeline-panel-head">
              <div><h2>04 · 执行状态与真实 Token</h2><p>真实 usage 由执行模块采集；不能从预测值回填。</p></div>
            </div>
            <div id="execution-output"></div>
            <div class="pipeline-actions" style="margin-top:15px">
              <button type="button" class="btn btn-primary" id="run-plan" disabled>${icon('arrow',{size:'small'})} 用 Qwen3 执行计划</button>
              <button type="button" class="btn" id="refresh-run" disabled>${icon('refresh',{size:'small'})} 刷新状态</button>
            </div>
            <p class="pipeline-note">真实执行日志还应包含 prompt_id、step_id、model_id、实际输入、生成设置、input_tokens 和 output_tokens；训练 CSV 不在前端伪造。</p>
          </section>
          <section class="pipeline-panel">
            <div class="pipeline-panel-head"><div><h2>接口联调状态</h2><p>便于检查哪些模块尚未完成对接。</p></div></div>
            <div class="pipeline-keyline"><span>ML · 任务计划</span><strong id="plan-contract-status">等待任务计划</strong></div>
            <div class="pipeline-keyline"><span>DL · 预测结果</span><strong id="prediction-status">等待 DL 接入</strong></div>
            <div class="pipeline-keyline"><span>Execution · 执行状态</span><strong id="execution-status">未开始</strong></div>
            <div class="pipeline-keyline"><span>当前前端模式</span><strong>${CONFIG.DEMO_MODE?'ML/DL 演示 · Qwen3 执行':'后端 API'}</strong></div>
            <div id="validation-error" class="workflow-validation" hidden role="alert"></div>
          </section>
        </div>
      </div>
      <div class="pipeline-report-card" style="margin-top:17px">
        <div><strong>05 · 交付给客户的优化报告</strong><p>最终报告可汇总 ML 子任务、DL 预测、真实执行数据与实施建议，支持 MD/PDF 下载。没有真实数据就保留空值。</p></div>
        <button class="btn btn-primary" id="generate-compiled-report" type="button">${icon('report',{size:'small'})} 生成关联报告</button>
      </div>
    </div>
  </section>`;
  $('generate-plan').addEventListener('click',handlePlan);
  $('load-example').addEventListener('click',loadExample);
  $('from-chat').addEventListener('click',()=>{
    const latest=[...session().messages].reverse().find(m=>m.role==='user');
    if(!latest)return showToast('该会话还没有用户消息');
    $('original-prompt').value=latest.content;
    preserveDraft();showToast('已从会话带入最新一条完整用户消息');
  });
  $('btn-plan-export').addEventListener('click',downloadTaskPlans);
  $('import-plan-file').addEventListener('change',e=>importTaskBundle(e.target.files?.[0]));
  $('import-pred-file').addEventListener('change',e=>importPredictions(e.target.files?.[0]));
  $('btn-pred-example').addEventListener('click',loadPredictionExample);
  $('predict-button').addEventListener('click',predict);
  $('run-plan').addEventListener('click',runPlan);
  $('refresh-run').addEventListener('click',refreshExecution);
  $('generate-compiled-report').addEventListener('click',compileReport);
  $('plan-select').addEventListener('change',(e)=>{
    const p=workflow().planBundle.plans.find(p=>p.prompt_id===e.target.value);
    if(!p)return;
    updateWorkflow(sessionId,{
      selectedPromptId:p.prompt_id,promptId:p.prompt_id,
      originalPrompt:p.original_prompt,
      predictions:null,execution:null
    });
    $('original-prompt').value=p.original_prompt;
    refreshAll();
  });
  $('plan-history').addEventListener('change',(e)=>{
    if(!e.target.value)return;
    try {
      const entry=selectPlanHistory(sessionId,e.target.value);
      selectedDagNodeId=null;
      $('original-prompt').value=entry.originalPrompt;
      refreshAll();
      showToast('已回看历史任务计划');
    } catch(err) {showIssue(err.message);}
  });
  loadModels();
  refreshAll();
  scheduleExecutionPoll();
  renderSidebarHistory('pipeline');
}
