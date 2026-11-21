/* SYH component embedded in the existing SmartSpace front end. */
const e=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const money=n=>typeof n==='number'?`$${n.toFixed(8)}`:'未提供';
const pct=n=>typeof n==='number'?`${n.toFixed(2)}%`:'无法计算';
const names={coding:'编程',math:'数学',reasoning:'分析推理',knowledge:'知识'};

export async function requestDemoPlan(prompt,{budget=.05,floor=.5,signal}={}) {
  return post('/api/v1/demo/plan',{prompt,budget_usd:budget,minimum_quality:floor},signal);
}
async function post(url,body,signal){
  const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal});
  const data=await response.json();if(!response.ok)throw new Error(data.error?.message||'Demo 请求失败');return data;
}
export function demoCard(route,baseline){
  const saving=route.comparison?.estimated_saving_usd;
  return `<article class="syh-path"><div class="syh-card-head"><b>路径 ${e(route.rank)} · ${route.plan_type==='direct'?'单模型直接完成':'多步骤分工'}</b><span>${money(route.estimated_total_cost_usd)}</span></div>
    <div class="syh-metrics"><span>质量参考 <b>${pct(route.estimated_quality*100)}</b></span><span>性价比 <b>${route.quality_per_usd===null?'零费用 / 未定义':route.quality_per_usd.toFixed(2)+' / USD'}</b></span></div>
    <p class="syh-saving">${saving===null||saving===undefined?'暂无可比基线':saving>=0?'预计节省 '+money(saving)+'（'+pct(route.comparison.estimated_saving_percent)+'）':'预计多花 '+money(-saving)}</p>
    <ol>${route.steps.map(s=>`<li><strong>${e(s.model_id)}</strong><small>${e(s.subtask_id)} · ${s.dimensions.map(d=>e(names[d]||d)).join(' / ')} · 依赖 ${e(s.depends_on.join('、')||'无')}</small><p>${e(s.function)}</p><small>预计输入 ${e(s.input_tokens_est)} / 输出 ${e(s.output_tokens_est)} Token</small></li>`).join('')}</ol>
    <details><summary>为什么选择 / 费用依据</summary><p>满足当前预算和质量门槛，按此区域的目标精确排名。费用含已配置的上下文、规划、汇总和重试。</p><p>对照模型：${e(baseline?.model_id||'无')}；质量是历史短板参考或已标明的情景假设，不是答案正确率。</p>${route.steps.map(s=>`<p>${e(s.model_id)}：${s.quality_evidence.map(q=>e(names[q.dimension]||q.dimension)+' '+pct(q.score*100)+'（门槛 '+pct(q.minimum*100)+'）').join('；')}</p>`).join('')}</details>
    <button type="button" class="btn btn-primary syh-choose" data-route="${e(route.route_id)}">选择此路径 · 模拟完成</button></article>`;
}
function resultHtml(result){
  return `<div class="syh-result-head"><h3>模拟交付结果</h3><span class="syh-tag">LLM 调用 0 · 实际费用未发生</span></div>
    <div class="syh-trace">${result.trace.map(t=>`<div><b>${e(t.subtask_id)} · ${e(t.model_id)}</b><small>模拟完成 · 依赖 ${e(t.depends_on.join('、')||'无')} · 预计 ${t.input_tokens_est} 输入 / ${t.output_tokens_est} 输出 Token</small></div>`).join('')}</div>
    <pre class="syh-answer">${e(result.example_answer)}</pre>
    <div class="syh-metrics"><span>预计费用 <b>${money(result.estimated_cost_usd)}</b></span><span>实际费用 <b>—（未调用）</b></span><span>实际质量 <b>—（未测量）</b></span></div>
    <div class="syh-bars"><label>对照方案预计费用 ${money(result.baseline?.estimated_cost_usd)}<progress max="${Math.max(result.baseline?.estimated_cost_usd||0,result.estimated_cost_usd,.00000001)}" value="${result.baseline?.estimated_cost_usd||0}"></progress></label><label>当前路径预计费用 ${money(result.estimated_cost_usd)}<progress max="${Math.max(result.baseline?.estimated_cost_usd||0,result.estimated_cost_usd,.00000001)}" value="${result.estimated_cost_usd}"></progress></label></div>
    <p class="syh-note">这是选中路径的模拟结果。示例内容由规则 / 模板产生，不代表这些模型实际回答，也不证明线上任务完成率。</p>
    <button class="btn syh-download" type="button">下载本次方案与结果 JSON</button><details><summary>未来真实执行接入口</summary><p>尚未启用。上线后在服务器配置 Adapter 和 API Key，再接入当前路径执行框架。网页不接收 API Key。</p></details>`;
}
export function downloadDemo(data){
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  const a=document.createElement('a');a.href=url;a.download='SmartToken-Demo-'+(data.plan?.plan_id||data.plan_id||'result')+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export function mountDemoWorkbench(container,plan,{result=null,onResult=()=>{}}={}) {
  if(new URLSearchParams(window.location.search).get('share')==='long')document.body.classList.add('syh-long-view');
  if(!document.getElementById('syh-demo-style')){
    const css=document.createElement('link');css.id='syh-demo-style';css.rel='stylesheet';css.href='/syh-assets/demo.css';document.head.append(css);
  }
  container.innerHTML=`<div class="syh-demo"><div class="syh-overview"><span class="syh-tag">算法 Demo · 模拟执行 · 零 LLM 调用</span><p>当前质量门槛 ${plan.minimum_quality}；比较模型 ${plan.callable_model_count} 个。${e(plan.unsupported_quality_dimensions.length?'部分能力缺历史证据，使用 0.5 情景假设：'+plan.unsupported_quality_dimensions.join('、'):'使用共同训练部分的历史能力参考。')}</p>
    <p>对照：${e(plan.baseline?.model_id||'暂无合格基线')} 直接完成 · 预计 ${money(plan.baseline?.estimated_cost_usd)}。节省为同一情景下的预计差额，不是已经省下的账单。</p></div>
    <div class="syh-tabs" role="tablist" aria-label="推荐方向">${plan.recommendations.map((g,i)=>`<button type="button" role="tab" aria-selected="${i===0}" data-group="${e(g.preference)}">${e(g.label)} <small>${g.routes.length} 条路径</small></button>`).join('')}</div>
    ${plan.recommendations.map((g,i)=>`<section class="syh-group" data-panel="${e(g.preference)}" ${i?'hidden':''}><p class="syh-note">${({cost_first:'质量达标后，完整预计费用最低的前三条。',balanced:'质量达标后，估计质量 / 完整费用最高的前三条。',quality_first:'当前预算内，估计质量最高的前三条。'})[g.preference]}</p><div class="syh-paths">${g.routes.map(r=>demoCard(r,plan.baseline)).join('')||'<p>此约束下暂无可行路径，请调整预算或门槛。</p>'}</div></section>`).join('')}
    <p class="syh-note">各区域可能出现同一路径；最多各三条，不足时显示实际数量。拆分由 Demo 规则产生；新任务 Token 使用训练均值与长度情景模拟。</p>
    <div class="syh-result" aria-live="polite" ${result?'':'hidden'}>${result?resultHtml(result):''}</div></div>`;
  const resultNode=container.querySelector('.syh-result');
  function bindDownload(value){container.querySelector('.syh-download')?.addEventListener('click',()=>downloadDemo({plan,result:value}));}
  if(result)bindDownload(result);
  container.querySelectorAll('[data-group]').forEach(button=>button.addEventListener('click',()=>{
    container.querySelectorAll('[data-group]').forEach(b=>b.setAttribute('aria-selected',String(b===button)));
    container.querySelectorAll('[data-panel]').forEach(p=>p.hidden=p.dataset.panel!==button.dataset.group);
  }));
  container.querySelectorAll('.syh-choose').forEach(button=>button.addEventListener('click',async()=>{
    container.querySelectorAll('.syh-choose').forEach(b=>b.disabled=true);
    resultNode.hidden=false;resultNode.textContent='正在按选中路径模拟步骤…';
    try{
      const selected=await post('/api/v1/demo/simulate',{plan_id:plan.plan_id,route_id:button.dataset.route});
      resultNode.innerHTML=resultHtml(selected);bindDownload(selected);onResult(selected);
      container.querySelectorAll('.syh-choose').forEach(b=>b.textContent=b.dataset.route===selected.route_id?'已选择此路径 · 再次查看':'选择此路径 · 模拟完成');
      resultNode.scrollIntoView({behavior:'smooth',block:'start'});
    }catch(error){resultNode.textContent=error.message;}
    finally{container.querySelectorAll('.syh-choose').forEach(b=>b.disabled=false);}
  }));
}
