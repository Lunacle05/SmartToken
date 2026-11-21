import {CONFIG} from '../config.js';
import {escapeHtml as e,makeId} from '../core/utils.js';

const names={coding:'编程',math:'数学',reasoning:'推理',knowledge:'知识',agents:'工具与智能体',
  multilingual:'多语言',multimodal:'多模态',instruction_following:'指令遵循（辅助）'};
const money=n=>typeof n==='number'&&Number.isFinite(n)?`$${n.toFixed(8)}`:'—';

export function renderRoutesHtml(view) {
  const routes=view.recommendations?view.recommendations.map((r,i)=>r.route?{...r.route,rank:i+1,label:r.label,preference:r.preference,same_as:r.same_as,historical_outcome:r.historical_outcome}:null):(view.routes||[]);
  const cards=routes.map((route,i)=>route?`<article class="route-card">
    <div class="subtask-head"><strong>路径 ${e(route.rank)} · ${e(route.label)}</strong>
      <span class="badge">${route.plan_type==='direct'?'Direct · 直接完成':'Split · 分步完成'}</span></div>
    <p class="route-cost">完整预计费用 ${money(route.estimated_total_cost_usd)}</p>
    ${typeof route.estimated_quality==='number'?`<p>路径质量代理 ${e((route.estimated_quality*100).toFixed(2))}%</p><p class="pipeline-footnote">性价比：${route.efficiency_status==='zero_cost_positive_quality'?'零增量费用，按质量排序':route.quality_per_usd===null?'未定义':e(route.quality_per_usd.toFixed(2))+' / USD'}</p>`:''}
    ${route.same_as?`<p class="pipeline-note">与 ${e({cost_first:'省钱推荐',balanced:'均衡推荐',quality_first:'质量推荐'}[route.same_as])} 选中同一路径</p>`:''}
    ${route.historical_outcome?`<p class="pipeline-footnote">选路后查得原记录：得分 ${e(route.historical_outcome.score)}，历史记录费用 ${money(route.historical_outcome.cost)}；原生成设置。</p>`:''}
    <p class="pipeline-footnote">其中规划 / 汇总 / 上下文 / 重试：${money(route.overhead_cost_est_usd)}</p>
    <ol class="route-steps">${route.steps.map(step=>`<li>
      <strong>${e(step.subtask_id)} · ${e(step.model_id)}</strong>
      <div class="dimensions">${step.dimensions.length?step.dimensions.map(d=>`<span class="dimension">${e(names[d]||d)}</span>`).join(''):'<span class="dimension">General / Chit-chat · 未进行维度质量评分</span>'}</div>
      <p class="route-function">${e(step.function)}</p>
      <p class="pipeline-footnote">依赖：${e(step.depends_on.join('、')||'无')} · ${e(step.provider)}</p>
      <p class="pipeline-footnote">预计输入 ${e(step.input_tokens_est)} / 输出 ${e(step.output_tokens_est)} Token</p>
      <p class="pipeline-footnote">本步基础费用 ${money(step.base_task_cost_est_usd)} · 上下文 ${money(step.context_cost_est_usd)}</p>
      <details><summary>历史能力依据</summary>${step.quality_evidence.map(q=>`<p class="pipeline-footnote">${e(names[q.dimension]||q.dimension)}：${q.score===null?'暂无':e(q.score)} · ${q.used_for_routing===false?'仅展示，不参与候选淘汰或质量排序':'门槛 '+(q.minimum===null?'未配置':e(q.minimum))}<br/>来源：${e(q.source||'暂无')}</p>`).join('')}</details>
    </li>`).join('')}</ol>
    ${(route.auxiliary_calls||[]).map(call=>`<p class="pipeline-footnote">${call.role==='planner'?'规划':'汇总'}模型：${e(call.model_id)} · 单次预计费用 ${money(call.cost_est_usd)}</p>`).join('')}
    <p class="pipeline-note">${route.quality_evidence_status==='configured'?'已满足配置的能力门槛':'能力证据或门槛未齐全'} · 本次回答正确性待验证</p>
  </article>`:`<article class="route-card"><strong>${e(view.recommendations[i].label)}</strong><p>当前约束下无可行方案</p></article>`).join('');
  const offline=view.data_mode?.startsWith('offline');
  return `<p class="pipeline-note">${offline?(view.data_mode==='offline_simulation'?'分步路径':'历史数据离线选路')+' · 参考模型 '+e(view.offline_model_count)+' 个':`${view.data_mode==='mock'?'':''}可调用模型 ${e(view.callable_model_count)} 个`} · 可行路径 ${e(view.routes?.length||0)} / 3${view.missing_routes?` · 缺少 ${e(view.missing_routes)} 条`:''}</p>
    ${cards?`<div class="route-grid">${cards}</div>`:'<div class="pipeline-empty">当前约束下没有可行路径。</div>'}
    ${(view.notes||[]).map(n=>`<p class="pipeline-footnote">${e(n)}</p>`).join('')}
    ${(view.candidate_rejections||[]).some(r=>r.reason_code==='QUALITY_UNKNOWN')?'<p class="pipeline-note">候选筛选受阻：模型能力评分、来源或质量门槛尚未齐全。</p>':''}
    <details><summary>查看候选淘汰原因</summary><pre class="route-debug">${e(JSON.stringify({candidate_filter:view.candidate_rejections||[],optimizer:view.rejections||[]},null,2))}</pre></details>`;
}

export function mountRouteWorkbench(container,getPrompt) {
  container.innerHTML=`<div class="pipeline-panel-head"><div><h2>模型路径 · 省钱 / 均衡 / 质量取舍</h2>
    <p>后台用任务计划、Token 预测与可调用模型计算；显示每个模型负责的具体任务。</p></div></div>
    <div class="route-controls"><label>评估方式<select class="input" id="route-mode"><option value="offline">任务路径推荐</option><option value="live">当前部署模型预览</option></select></label>
      <label>偏好<select class="input" id="route-priority"><option value="balanced">均衡</option><option value="cost_first">省钱</option><option value="quality_first">质量优先</option></select></label>
      <label>预算 USD<input class="input" id="route-budget" type="number" min="0" step="0.01" value="0.05"/></label>
      <label>每次输出上限<input class="input" id="route-cap" type="number" min="1" max="131072" step="1" value="32768"/></label>
      <button class="btn btn-primary" id="route-preview" type="button">计算推荐路径</button></div>
    <div class="route-controls"><label>任务样例<select class="input" id="route-sample"><option value="">正在读取离线样例…</option></select></label><button class="btn" id="route-load-sample" type="button">载入问题</button></div>
    <p class="pipeline-footnote" id="route-offline-status">可自由输入任务，比较三类各最多三条路径，并选择路径查看任务结果。</p>
    <div id="route-output" aria-live="polite"><div class="pipeline-empty">填入上方完整 Prompt 后，点击计算查看模型路径。</div></div>`;
  const button=container.querySelector('#route-preview'),output=container.querySelector('#route-output');
  let generation=0,lastKey=null,samples=[];
  const inputKey=()=>JSON.stringify([getPrompt(),...Array.from(container.querySelectorAll('input,select')).map(el=>el.value)]);
  function invalidate() {
    generation++;
    lastKey=inputKey();
    output.textContent='输入或约束已变更，请重新计算路径。';
  }
  container.querySelectorAll('input').forEach(input=>input.addEventListener('input',invalidate));
  container.querySelectorAll('select').forEach(input=>input.addEventListener('change',invalidate));
  container.querySelector('#route-mode').addEventListener('change',()=>{
    const cap=container.querySelector('#route-cap');cap.max=container.querySelector('#route-mode').value==='offline'?'131072':'8192';
    if(Number(cap.value)>Number(cap.max))cap.value=cap.max;
  });
  container.querySelector('#route-load-sample').addEventListener('click',()=>{
    const sample=samples.find(s=>s.sample_id===container.querySelector('#route-sample').value);
    if(!sample)return;
    document.getElementById('original-prompt').value=sample.prompt;
    if(document.getElementById('supplementary-material'))document.getElementById('supplementary-material').value='';
    invalidate();
  });
  fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}/api/v1/offline/catalog`).then(async response=>{
    if(!response.ok)throw new Error('离线数据尚未配置');
    const catalog=await response.json();samples=catalog.samples;
    container.querySelector('#route-sample').innerHTML=samples.map(s=>`<option value="${e(s.sample_id)}">${e(s.label)} · ${e(s.sample_id.slice(-8))}</option>`).join('');
    container.querySelector('#route-offline-status').textContent=`比较候选 ${catalog.model_ids.length} 个 · 实验质量门槛 ${catalog.minimum_quality} · 支持自由输入；也可载入示例。`;
  }).catch(error=>container.querySelector('#route-offline-status').textContent=error.message);
  // Invalidate visible old recommendations immediately after prompt edits.
  document.getElementById('original-prompt')?.addEventListener('input',invalidate);
  document.getElementById('supplementary-material')?.addEventListener('input',invalidate);
  button.addEventListener('click',async()=>{
    const original_prompt=getPrompt();
    const budget=Number(container.querySelector('#route-budget').value);
    const cap=Number(container.querySelector('#route-cap').value);
    const mode=container.querySelector('#route-mode').value,priority=container.querySelector('#route-priority').value;
    if(!original_prompt.trim()||!Number.isFinite(budget)||budget<0||!Number.isInteger(cap)||cap<1||cap>(mode==='offline'?131072:8192)){
      output.textContent='请输入完整 Prompt、有效非负预算及范围内的整数输出上限。';return;
    }
    const ticket=++generation,key=inputKey();
    lastKey=key;
    button.disabled=true;output.textContent='正在计算可行路径…';
    try {
      if(mode==='offline'){
        const {requestDemoPlan,mountDemoWorkbench}=await import('/syh-assets/demo-workbench.js');
        const demo=await requestDemoPlan(original_prompt,{budget});
        if(ticket!==generation||key!==inputKey())return;
        mountDemoWorkbench(output,demo);return;
      }
      const request={schema_version:'1.0',request_id:makeId('routes'),original_prompt,
        constraints:{budget_usd:budget,quality_priority:priority,max_subtasks:4,allow_split:true},
        generation:{temperature:0,max_output_tokens:cap}};
      const response=await fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}/api/v1/${mode==='offline'?'offline/':''}routes`,{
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
