/* 只展示安全投影；Mock、预测和 Provider Actual 严格分栏。 */
const $ = id => document.getElementById(id);
const el = (tag, text, cls='') => {const n=document.createElement(tag); n.textContent=String(text??''); n.className=cls; return n;};
const fmt = n => Number.isSafeInteger(n) && n>=0 ? n.toLocaleString('zh-CN') : '未知';
const amount = n => typeof n==='number' && Number.isFinite(n) && n>=0 ? n : null;
const usd = n => amount(n)!==null ? '$'+n.toFixed(6) : '未知';
const credential = n => /^(sk-|gh[pousr]_|github_pat_|AKIA|ASIA|Bearer:)/i.test(n);
const tag = n => typeof n==='string' && /^[A-Za-z0-9][A-Za-z0-9._:+-]{0,159}$/.test(n) && !/[\r\n]/.test(n) && !/^[A-Za-z]:/.test(n) && !credential(n) ? n : 'unspecified';
const modelTag = n => typeof n==='string' && /^[A-Za-z0-9][A-Za-z0-9._:/+-]{0,159}$/.test(n) && !/[\r\n]/.test(n) && !/^[A-Za-z]:/.test(n) && !credential(n) && n.split('/').every(p=>p&&!['.','..'].includes(p)) ? n : 'unspecified';
const equalAmount = (a,b) => amount(a)!==null && amount(b)!==null && Math.abs(a-b)<=1e-12;
const sid = n => typeof n==='string' && /^(DIRECT|T[0-9]+|PLANNER|MERGE)$/.test(n) ? n : 'unspecified';
const choice = (n,values,fallback='unspecified') => values.includes(n) ? n : fallback;
const code = n => typeof n==='string' && /^[A-Z][A-Z0-9_]{0,63}$/.test(n) ? n : 'UNSPECIFIED_ERROR';
const token = n => Number.isSafeInteger(n) && n>=0 ? n : null;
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
  if(!res.ok)throw Error('HTTP '+res.status+' · '+code(data.error?.code));
  return data;
}
function showPreview(data){
  if(data?.request_id!==request.request_id||!Array.isArray(data.routes))throw Error('预览响应身份或结构不匹配');
  const box=$('routes');box.replaceChildren(el('p',`${choice(data.status,['ready','infeasible'])} · ${tag(data.request_id)} · ${data.routes.length} 条路线`,'muted'));
  for(const [index,route] of data.routes.entries()){
    const card=el('article','', 'step');card.append(el('strong',`候选 ${index+1} · ${choice(route.plan_type,['direct','split'])} · 预计费用 ${usd(route.estimated_total_cost_usd)}`));
    for(const step of Array.isArray(route.steps)?route.steps:[])card.append(el('p',`${sid(step.subtask_id)} → ${modelTag(step.model_id)} · 预计输入 ${fmt(step.input_tokens_est)} / 输出 ${fmt(step.output_tokens_est)} Token`,'muted'));
    box.append(card);
  }
  box.append(el('p',data.status==='ready'?'预览不会执行；运行时重新计算 Top-1，不锁定预览路线。':'预算、能力或质量证据不足，不能执行。','warn'));
}
function safeView(data, expectedRequest=request){
  if(!data||data.execution_view_version!=='1.1'||data.request_id!==expectedRequest.request_id||!Array.isArray(data.steps)||!['completed','failed'].includes(data.status)||(result&&data.status!==result.status))throw Error('执行视图版本、身份或结构不匹配');
  const mode=choice(data.mode,['real_execution','course_mock','mock','simulation_only','unspecified']);
  const provenance=choice(data.source?.usage_provenance,['provider','mock','estimated','unavailable','unspecified']);
  const provider=mode==='real_execution'&&provenance==='provider';
  const journal=data.accounting?.journal_receipts_verified===true;
  const ledger=data.accounting?.ledger_accounting_consistent===true;
  const catalog=data.accounting?.catalog_prices_verified===true;
  const steps=data.steps.map(s=>{
    const rates=s.pricing?.pricing;
    const priced=rates&&amount(rates.input_usd_per_1m)!==null&&amount(rates.output_usd_per_1m)!==null;
    const actual=provider&&journal&&ledger&&s.usage_source==='provider'&&s.cost_matches_catalog===true&&
      s.attempt_source==='call_started'&&Number.isSafeInteger(s.attempt)&&s.attempt>0&&
      ['succeeded','failed'].includes(s.execution_status)&&sid(s.subtask_id)!=='unspecified'&&modelTag(s.model_id)!=='unspecified'&&
      token(s.actual_input_tokens)!==null&&token(s.actual_output_tokens)!==null&&priced&&
      equalAmount(s.actual_cost_usd,(s.actual_input_tokens*rates.input_usd_per_1m+s.actual_output_tokens*rates.output_usd_per_1m)/1e6)&&
      equalAmount(s.actual_cost_usd,s.ledger_cost_usd);
    return {subtask_id:sid(s.subtask_id),model_id:modelTag(s.model_id),planned_model_id:s.planned_model_id?modelTag(s.planned_model_id):null,
      step_kind:choice(s.step_kind,['task','planner','merge','overhead']),is_overhead:s.is_overhead===true,
      attempt:Number.isSafeInteger(s.attempt)&&s.attempt>0?s.attempt:null,
      attempt_source:choice(s.attempt_source,['call_started','receipt_order','trace_order','not_executed']),
      execution_status:choice(s.execution_status,['succeeded','failed','not_executed']),
      depends_on:Array.isArray(s.depends_on)?s.depends_on.map(sid):[],
      input_tokens_est:token(s.input_tokens_est),output_tokens_est:token(s.output_tokens_est),
      actual_input_tokens:actual?s.actual_input_tokens:null,actual_output_tokens:actual?s.actual_output_tokens:null,
      actual_cost_usd:actual?s.actual_cost_usd:null,
      reported_input_tokens:token(s.reported_input_tokens),reported_output_tokens:token(s.reported_output_tokens),
      usage_source:actual?'provider':provenance==='mock'||['course_mock','mock','simulation_only'].includes(mode)?'mock':choice(s.usage_source,['mock','estimated','unavailable'],'unavailable'),
      ledger_cost_usd:amount(s.ledger_cost_usd),latency_ms:amount(s.latency_ms),error:s.error?{code:code(s.error.code)}:null,
      pricing:s.pricing?{pricing:{input_usd_per_1m:amount(s.pricing.pricing?.input_usd_per_1m),output_usd_per_1m:amount(s.pricing.pricing?.output_usd_per_1m)},price_date:tag(s.pricing.price_date)}:null};
  });
  const executed=steps.filter(s=>s.attempt!==null),overhead=executed.filter(s=>s.is_overhead);
  const taskSum=executed.filter(s=>!s.is_overhead).reduce((total,s)=>total+(s.actual_cost_usd??0),0);
  const overheadSum=overhead.reduce((total,s)=>total+(s.actual_cost_usd??0),0);
  const counts=data.attempt_count===executed.length&&data.overhead_attempt_count===overhead.length;
  const complete=provider&&journal&&ledger&&catalog&&counts&&data.actual_usage_complete===true&&executed.length>0&&
    executed.every(s=>s.usage_source==='provider')&&!(data.status==='completed'&&steps.some(s=>s.attempt===null))&&
    equalAmount(data.accounting.trace_task_cost_usd,taskSum)&&equalAmount(data.accounting.trace_overhead_cost_usd,overheadSum)&&
    equalAmount(data.accounting.ledger_total_cost_usd,taskSum+overheadSum)&&equalAmount(data.actual_total_cost_usd,taskSum+overheadSum)&&
    equalAmount(data.accounting.ledger_overhead_cost_usd,overheadSum)&&equalAmount(data.actual_overhead_cost_usd,overheadSum);
  // 总额未知时仍可展示独立核验完整的 overhead；不能用响应中的非空小计替代回执。
  const overheadComplete=provider&&journal&&ledger&&counts&&overhead.every(s=>s.usage_source==='provider')&&
    equalAmount(data.accounting.trace_overhead_cost_usd,overheadSum)&&equalAmount(data.accounting.ledger_overhead_cost_usd,overheadSum)&&
    equalAmount(data.actual_overhead_cost_usd,overheadSum);
  return {execution_view_version:data.execution_view_version,request_id:data.request_id,status:data.status,mode,
    source:{planner:tag(data.source?.planner),predictor:tag(data.source?.predictor),usage_provenance:provenance},
    selected_plan:choice(data.selected_plan,['direct','split'],null),error:data.error?{code:code(data.error.code)}:null,
    steps,actual_usage_complete:complete,estimated_total_cost_usd:amount(data.estimated_total_cost_usd),
    overhead_cost_est_usd:amount(data.overhead_cost_est_usd),actual_total_cost_usd:complete?amount(data.actual_total_cost_usd):null,
    actual_overhead_cost_usd:overheadComplete?amount(data.actual_overhead_cost_usd):null,
    accounting:{journal_receipts_verified:journal,catalog_prices_verified:catalog,
      ledger_accounting_consistent:ledger,
      ledger_total_cost_usd:amount(data.accounting?.ledger_total_cost_usd),ledger_overhead_cost_usd:amount(data.accounting?.ledger_overhead_cost_usd)}};
}
export {safeView};
function showResult(data,detail){
  const box=$('execution');box.replaceChildren(el('p',`${choice(data.status,['completed','failed'])} · ${tag(data.request_id)}`,'muted'));
  if(!detail){box.append(el('p','审计视图不可用；不从原始回执推断 Actual，也不展示原始回答。','warn'));return;}
  box.append(el('p',`模式 ${detail.mode} · Planner ${detail.source.planner} · Predictor ${detail.source.predictor} · Usage provenance ${detail.source.usage_provenance}`,'muted'));
  if(detail.mode==='course_mock'&&typeof data.final_answer==='string'&&data.final_answer){
    const answer=el('article','','step');
    answer.append(el('strong','课程模拟生成'));
    answer.append(el('p',data.final_answer,'muted'));
    answer.append(el('p','仅用于本地课程演示；不作为 Provider Actual 或真实模型输出。','warn'));
    box.append(answer);
  }
  if(detail.error)box.append(el('p',detail.error.code,'error'));
  box.append(el('p',`预计总费用 ${usd(detail.estimated_total_cost_usd)}（其中 overhead/预留 ${usd(detail.overhead_cost_est_usd)}） · Provider Actual ${usd(detail.actual_total_cost_usd)} · 实际完整 ${detail.actual_usage_complete?'是':'否'}`,'muted'));
  box.append(el('p',`原账本总额 ${usd(detail.accounting.ledger_total_cost_usd)} · 其中规划/合并 ${usd(detail.accounting.ledger_overhead_cost_usd)} · 账本对账 ${detail.accounting.ledger_accounting_consistent?'一致':'不一致或不可确认'}（账本额不等于 Provider Actual）`,'muted'));
  if(detail.mode!=='real_execution')box.append(el('p','本次不是已标识的 Real 执行；历史 unspecified 不追认模式，Mock 不作为 Provider Actual。','warn'));
  for(const s of detail.steps){
    const card=el('article','', 'step');card.append(el('strong',`${s.subtask_id} [${s.step_kind}] → ${s.model_id} · attempt ${s.attempt??'未执行'} · ${s.execution_status}`));
    if(s.planned_model_id&&s.planned_model_id!==s.model_id)card.append(el('p',`计划模型 ${s.planned_model_id}；以上为实际回执模型`,'warn'));
    card.append(el('p',`输入 Token：基础预测 ${fmt(s.input_tokens_est)} · Provider Actual ${fmt(s.actual_input_tokens)}`,'muted'));
    card.append(el('p',`输出 Token：基础预测 ${fmt(s.output_tokens_est)} · Provider Actual ${fmt(s.actual_output_tokens)}`,'muted'));
    card.append(el('p',`来源 ${s.usage_source} · 实际费用 ${usd(s.actual_cost_usd)} · 耗时 ${s.latency_ms??'未知'} ms · attempt 依据 ${s.attempt_source}`,'muted'));
    if(s.usage_source!=='provider')card.append(el('p',`非 Actual 回执输入/输出 ${fmt(s.reported_input_tokens)} / ${fmt(s.reported_output_tokens)} · 原账本额 ${usd(s.ledger_cost_usd)}`,'muted'));
    if(s.pricing)card.append(el('p',`运行时目录单价 / 百万 Token：输入 ${usd(s.pricing.pricing.input_usd_per_1m)} · 输出 ${usd(s.pricing.pricing.output_usd_per_1m)} · 日期 ${s.pricing.price_date}`,'muted'));
    if(s.error)card.append(el('p',s.error.code,'error'));
    if(s.depends_on.length)card.append(el('p','依赖：'+s.depends_on.join(' → '),'muted'));
    box.append(card);
  }
}
async function status(){
  try{const s=await api('/api/integration/status');configured=s.mode==='integrated'&&s.real_configured;
      $('status').textContent=configured?'集成网关已配置（不代表模型已就绪）；执行模式以本次持久化来源为准。':'当前未配置集成执行上游。';
      notice(configured?'可开始预览':'执行上游尚未配置',!configured);
  }catch(e){configured=false;notice(e.message,true);}buttons();
}
$('preview').addEventListener('click',async()=>{
  if(busy||!configured)return;busy=true;buttons();
  try{request=collect();preview=result=view=null;notice('正在请求任务计划、候选模型和 Token 预测…');
      preview=await api('/api/v1/routes',request);showPreview(preview);notice(preview.status==='ready'?'预览完成':'没有可执行候选',preview.status!=='ready');}
  catch(e){preview=null;notice(e.message,true);}finally{busy=false;buttons();}
});
$('run').addEventListener('click',async()=>{
  if(busy||!request||preview?.status!=='ready')return;busy=true;buttons();
  notice('执行中；相同 request_id 幂等，不要更换 ID 重试以免重复调用。');
  try{const response=await api('/api/v1/run',request);
      if(response?.request_id!==request.request_id||!['completed','failed'].includes(response.status))throw Error('执行响应身份或结构不匹配；请先检查原请求记录');
      result={request_id:response.request_id,status:response.status,final_answer:response.final_answer};
      try{view=safeView(await api('/api/v1/runs/'+encodeURIComponent(request.request_id)+'/view'));}
      catch(e){view=null;notice('执行已返回，但审计视图不可用：'+e.message,true);}
      showResult(result,view);
      if(view)notice(result.status==='completed'?`执行完成 · ${view.mode} · Provider Actual ${view.actual_usage_complete?'完整':'未知或不完整'}`:'执行未完成，详见安全错误码。',result.status!=='completed');}
  catch(e){notice('请求可能已到达模型！先查看原请求日志，不要更换 ID 重试。'+e.message,true);}
  finally{busy=false;buttons();}
});
$('download').addEventListener('click',()=>{
  if(!result)return;const payload={export_version:'1.1',mode:view?.mode??'unspecified',run_summary:{request_id:result.request_id,status:result.status},
    simulated_final_answer:(view?.mode==='course_mock'&&typeof result.final_answer==='string')?result.final_answer:null,
    execution_view:view,
    note:'仅安全展示投影，无原始指令、Prompt、模型输出；课程模拟生成单独标记，预测、Mock、账本额和 Provider Actual 分开，未知为 null。'};
  const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));
  const link=el('a','');link.href=url;link.download='smarttoken-execution-'+tag(result.request_id)+'.json';link.click();URL.revokeObjectURL(url);
});
status();
