/* Shared safe projection of the formal ExecutionView 1.1. */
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

export function safeView(data, expectedRequest) {
  if(!data||data.execution_view_version!=='1.1'||data.request_id!==expectedRequest.request_id||!Array.isArray(data.steps)||!['completed','failed'].includes(data.status))
    throw Error('执行视图版本、身份或结构不匹配');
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
export const viewFormatters={fmt,usd};
