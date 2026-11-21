/* Real four-member UI. Never pass preview estimates off as actual Usage. */
const $ = id => document.getElementById(id);
const el = (tag, text, cls='') => {const n=document.createElement(tag); n.textContent=String(text??''); n.className=cls; return n;};
const fmt = n => Number.isInteger(n) ? n.toLocaleString('zh-CN') : '未知';
const usd = n => typeof n==='number' && Number.isFinite(n) ? '$'+n.toFixed(6) : '未知';
let request=null, preview=null, result=null, view=null, configured=false, busy=false;
function notice(s,err=false){$('notice').textContent=s;$('notice').className=err?'error':'muted';}
function buttons(){ $('preview').disabled=busy||!configured; $('run').disabled=busy||!configured||!request||preview?.status!=='ready'||!!result; $('download').disabled=busy||!result; }
for(const id of ['prompt','budget','priority','maxsub','maxtokens','split'])$(id).addEventListener('input',()=>{
  request=preview=result=view=null;
  $('routes').replaceChildren(el('p','参数已变更，请重新预览。','muted'));
  $('execution').replaceChildren(el('p','尚未执行。','muted')); buttons();
});
function collect(){
  const prompt=$('prompt').value.trim(),budget=Number($('budget').value),max=Number($('maxtokens').value);
  if(!prompt)throw Error('Prompt 不能为空');
  if(!$('budget').value||!Number.isFinite(budget)||budget<0)throw Error('预算必须是非负数字');
  if(!Number.isInteger(max)||max<1||max>8192)throw Error('最大输出 Token 必须为 1–8192');
  return {schema_version:'1.0',request_id:'real-'+crypto.randomUUID(),original_prompt:prompt,
    constraints:{budget_usd:budget,quality_priority:$('priority').value,max_subtasks:Number($('maxsub').value),allow_split:$('split').checked},
    generation:{temperature:0.2,max_output_tokens:max}};
}
async function api(path,payload){
  const res=await fetch(path,payload?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}:{});
  const data=await res.json().catch(()=>({}));
  if(!res.ok){const e=data.error?.message||data.error||data.message||'请求失败';throw Error('HTTP '+res.status+': '+(typeof e==='string'?e:JSON.stringify(e)));}
  return data;
}
function showPreview(data){
  const box=$('routes');box.replaceChildren(el('p',`${data.status} · ${data.request_id} · ${data.routes?.length||0} 条路线`,'muted'));
  for(const route of data.routes||[]){
    const card=el('article','', 'step');card.append(el('strong',`候选 ${route.rank} · ${route.plan_type} · 预计费用 ${usd(route.estimated_total_cost_usd)}`));
    for(const step of route.steps||[])card.append(el('p',`${step.subtask_id} → ${step.model_id} · 预计输入 ${fmt(step.input_tokens_est)} / 输出 ${fmt(step.output_tokens_est)} Token · ${step.function}`,'muted'));
    box.append(card);
  }
  box.append(el('p',data.status==='ready'?'预览不会执行；Real 运行时重新计算 Top-1。':'预算、能力或质量证据不足，不能执行。','warn'));
}
function showResult(data,detail){
  const box=$('execution');box.replaceChildren(el('p',`${data.status} · ${data.request_id} · ${data.selected_plan||'无方案'}`,'muted'));
  if(data.error)box.append(el('p',`${data.error.code||'FAILED'} · ${data.error.message||''}`,'error'));
  if(detail?.steps?.length){
    box.append(el('p',`本次执行版预计费用 ${usd(detail.estimated_total_cost_usd)} · 实际计费 ${usd(detail.actual_total_cost_usd)}`,'muted'));
    for(const s of detail.steps){
      const card=el('article','', 'step');card.append(el('strong',`${s.subtask_id} → ${s.model_id} · ${s.execution_status}`));
      card.append(el('p',`输入 Token：预计 ${fmt(s.input_tokens_est)} · 实际 ${fmt(s.actual_input_tokens)}`,'muted'));
      card.append(el('p',`输出 Token：预计 ${fmt(s.output_tokens_est)} · 实际 ${fmt(s.actual_output_tokens)}`,'muted'));
      card.append(el('p',`Usage 来源 ${s.usage_source} · 实际费用 ${usd(s.actual_cost_usd)}`,'muted'));
      if(s.depends_on?.length)card.append(el('p','依赖：'+s.depends_on.join(' → '),'muted'));
      box.append(card);
    }
  } else {
    box.append(el('p','本次执行版审计视图不可用，仅展示执行回执，不拿预览值代替。','warn'));
    for(const s of data.execution_trace||[])box.append(el('p',`${s.subtask_id} → ${s.model_id} · 实际 ${fmt(s.actual_input_tokens)} / ${fmt(s.actual_output_tokens)} Token · ${s.usage_source}`,'muted'));
  }
  if(data.final_answer){box.append(el('strong','最终模型回答'));box.append(el('pre',data.final_answer));}
}
async function status(){
  try{const s=await api('/api/integration/status');configured=s.mode==='integrated'&&s.real_configured;
      $('status').textContent=configured?'集成网关已配置；请预览检测真实上游服务。':'当前是 LLC 独立推荐版。请访问 6007 集成网页以启用 Real。';
      notice(configured?'可开始预览':'Real 尚未配置',!configured);
  }catch(e){configured=false;notice(e.message,true);}buttons();
}
$('preview').addEventListener('click',async()=>{
  if(busy||!configured)return;busy=true;buttons();
  try{request=collect();preview=result=view=null;notice('正在请求 LY TaskPlan、YJR Candidates 和 LLC Predictor…');
      preview=await api('/api/v1/routes',request);showPreview(preview);notice(preview.status==='ready'?'预览完成':'没有可执行候选',preview.status!=='ready');}
  catch(e){preview=null;notice(e.message,true);}finally{busy=false;buttons();}
});
$('run').addEventListener('click',async()=>{
  if(busy||!request||preview?.status!=='ready')return;busy=true;buttons();
  notice('真实执行中；相同 request_id 幂等，不要强制用新 ID 重试以免重复调用。');
  try{result=await api('/api/v1/run',request);
      try{view=await api('/api/v1/runs/'+encodeURIComponent(request.request_id)+'/view');}
      catch(e){view=null;notice('执行已返回，但审计视图不可用：'+e.message,true);}
      showResult(result,view);notice(result.status==='completed'?'执行完成；实际 Token 仅来自 Provider。':'执行未完成，详见错误。',result.status!=='completed');}
  catch(e){notice('请求可能已到达模型！先查看后端日志，不要更换 ID 重试。'+e.message,true);}
  finally{busy=false;buttons();}
});
$('download').addEventListener('click',()=>{
  if(!result)return;const payload={export_version:'1.0',mode:'real_execution',run_result:result,execution_view:view,
    note:'预估与真实值分开；只有 Provider Usage 是 Actual。'};
  const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));
  const link=el('a','');link.href=url;link.download='smarttoken-real-'+result.request_id+'.json';link.click();URL.revokeObjectURL(url);
});
status();
