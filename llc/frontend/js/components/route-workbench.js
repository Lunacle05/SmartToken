import {CONFIG} from '../config.js';
import {escapeHtml as e,makeId} from '../core/utils.js';

const names={coding:'编程',math:'数学',reasoning:'推理',knowledge:'知识',agents:'工具与智能体',
  multilingual:'多语言',multimodal:'多模态',instruction_following:'指令遵循'};
const money=n=>typeof n==='number'&&Number.isFinite(n)?`$${n.toFixed(8)}`:'—';

export function renderRoutesHtml(view) {
  const cards=(view.routes||[]).map(route=>`<article class="route-card">
    <div class="subtask-head"><strong>路径 ${e(route.rank)} · ${e(route.label)}</strong>
      <span class="badge">${route.plan_type==='direct'?'Direct · 直接完成':'Split · 分步完成'}</span></div>
    <p class="route-cost">完整预计费用 ${money(route.estimated_total_cost_usd)}</p>
    <p class="pipeline-footnote">其中规划 / 汇总 / 上下文 / 重试：${money(route.overhead_cost_est_usd)}</p>
    <ol class="route-steps">${route.steps.map(step=>`<li>
      <strong>${e(step.subtask_id)} · ${e(step.model_id)}</strong>
      <div class="dimensions">${step.dimensions.map(d=>`<span class="dimension">${e(names[d]||d)}</span>`).join('')}</div>
      <p class="route-function">${e(step.function)}</p>
      <p class="pipeline-footnote">依赖：${e(step.depends_on.join('、')||'无')} · ${e(step.provider)}</p>
      <p class="pipeline-footnote">预计输入 ${e(step.input_tokens_est)} / 输出 ${e(step.output_tokens_est)} Token</p>
      <p class="pipeline-footnote">本步基础费用 ${money(step.base_task_cost_est_usd)} · 上下文 ${money(step.context_cost_est_usd)}</p>
      <details><summary>历史能力依据</summary>${step.quality_evidence.map(q=>`<p class="pipeline-footnote">${e(names[q.dimension]||q.dimension)}：${q.score===null?'暂无':e(q.score)} · 门槛 ${q.minimum===null?'未配置':e(q.minimum)}<br/>来源：${e(q.source||'暂无')}</p>`).join('')}</details>
    </li>`).join('')}</ol>
    ${(route.auxiliary_calls||[]).map(call=>`<p class="pipeline-footnote">${call.role==='planner'?'规划':'汇总'}模型：${e(call.model_id)} · 单次预计费用 ${money(call.cost_est_usd)}</p>`).join('')}
    <p class="pipeline-note">${route.quality_evidence_status==='configured'?'已满足配置的能力门槛':'能力证据或门槛未齐全'} · 本次回答正确性待验证</p>
  </article>`).join('');
  return `<p class="pipeline-note">${view.data_mode==='mock'?'Mock 联调数据 · ':''}可调用模型 ${e(view.callable_model_count)} 个 · 可行路径 ${e(view.routes?.length||0)} / 3${view.missing_routes?` · 缺少 ${e(view.missing_routes)} 条`:''}</p>
    ${cards?`<div class="route-grid">${cards}</div>`:'<div class="pipeline-empty">当前约束下没有可行路径。</div>'}
    ${(view.notes||[]).map(n=>`<p class="pipeline-footnote">${e(n)}</p>`).join('')}
    ${(view.candidate_rejections||[]).some(r=>r.reason_code==='QUALITY_UNKNOWN')?'<p class="pipeline-note">候选筛选受阻：模型能力评分、来源或质量门槛尚未齐全。</p>':''}
    <details><summary>查看候选淘汰原因</summary><pre class="route-debug">${e(JSON.stringify({candidate_filter:view.candidate_rejections||[],optimizer:view.rejections||[]},null,2))}</pre></details>`;
}

export function mountRouteWorkbench(container,getPrompt) {
  container.innerHTML=`<div class="pipeline-panel-head"><div><h2>最优模型路径 · 前三名</h2>
    <p>后台用任务计划、Token 预测与可调用模型计算；显示每个模型负责的具体任务。</p></div></div>
    <div class="route-controls"><label>预算 USD<input class="input" id="route-budget" type="number" min="0" step="0.01" value="0.05"/></label>
      <label>每次输出上限<input class="input" id="route-cap" type="number" min="1" max="8192" step="1" value="512"/></label>
      <button class="btn btn-primary" id="route-preview" type="button">计算三条可行路径</button></div>
    <p class="pipeline-footnote">按完整预计费用排序；不足三条按实际数量显示。预览不调用执行模型。</p>
    <div id="route-output" aria-live="polite"><div class="pipeline-empty">填入上方完整 Prompt 后，点击计算查看模型路径。</div></div>`;
  const button=container.querySelector('#route-preview'),output=container.querySelector('#route-output');
  let generation=0,lastKey=null;
  const inputKey=()=>JSON.stringify([getPrompt(),container.querySelector('#route-budget').value,container.querySelector('#route-cap').value]);
  function invalidate() {
    generation++;
    lastKey=inputKey();
    output.textContent='输入或约束已变更，请重新计算路径。';
  }
  container.querySelectorAll('input').forEach(input=>input.addEventListener('input',invalidate));
  // Invalidate visible old recommendations immediately after prompt edits.
  document.getElementById('original-prompt')?.addEventListener('input',invalidate);
  document.getElementById('supplementary-material')?.addEventListener('input',invalidate);
  button.addEventListener('click',async()=>{
    const original_prompt=getPrompt();
    const budget=Number(container.querySelector('#route-budget').value);
    const cap=Number(container.querySelector('#route-cap').value);
    if(!original_prompt.trim()||!Number.isFinite(budget)||budget<0||!Number.isInteger(cap)||cap<1||cap>8192){
      output.textContent='请输入完整 Prompt、有效非负预算及 1–8192 的整数输出上限。';return;
    }
    const ticket=++generation,key=inputKey();
    lastKey=key;
    button.disabled=true;output.textContent='正在计算可行路径…';
    try {
      const request={schema_version:'1.0',request_id:makeId('routes'),original_prompt,
        constraints:{budget_usd:budget,quality_priority:'cost_first',max_subtasks:4,allow_split:true},
        generation:{temperature:0,max_output_tokens:cap}};
      const response=await fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}/api/v1/routes`,{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request)});
      const data=await response.json();
      if(ticket!==generation||key!==inputKey())return;
      if(!response.ok)throw new Error(`${data.error?.code||'路径服务暂不可用'}：${data.error?.message||data.error||data.detail||response.status}`);
      if(data.routing_view_version!=='1.0'||!Array.isArray(data.routes))throw new Error('路径服务返回格式不完整');
      output.innerHTML=renderRoutesHtml(data);
    }catch(error){if(ticket===generation)output.textContent=String(error.message||error);}
    finally{button.disabled=false;}
  });
  return ()=>{if(lastKey!==null&&lastKey!==inputKey())invalidate();};
}
