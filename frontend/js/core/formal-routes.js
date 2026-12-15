/* Rendering for the formal /api/v1/routes view (routing_view_version 1.0). */
import {escapeHtml} from './utils.js';
import {buildDag,dagHtml,taskPlanSteps} from './dag.js';
import {STRATEGIES, preferenceRoute, routeSignature, resolveDisplayRoute} from './route-choice.js';
import {displayCost,displayPerMillion,currencyCode,currencyNote} from './cost-display.js';
import {displayMaterialText,materialDisplayCopy} from './material-display.js';
import {referenceQuotesHtml} from './reference-quotes.js?v=5.4';
import {candidateEvidenceTableHtml} from '../services/candidate-evidence-view.js';

const preferenceNames={cost_first:'省钱',balanced:'均衡',quality_first:'质量'};
const preferenceObjectives={
  cost_first:'满足能力和上下文约束后，优先完整预计费用最低；质量未知则标记待核验',
  balanced:'仅在完整同尺度评分可比时寻找成本／质量折中点；证据不足时按费用决胜',
  quality_first:'同一任务结构内优先完整质量证据；部分同协议分项仅做研究性比较，不当作最终答案质量'};
const estimatedObjectives={
  cost_first:'满足能力和上下文约束后，优先完整预计费用最低',
  balanced:'在能力和上下文约束下平衡预计费用和规划分；规划分包含估计值',
  quality_first:'在能力和上下文约束下优先规划分更高的路线；规划分包含估计值'};

export function routeIdentity(route) {
  return route.plan_type+'|'+route.steps.map(s=>s.subtask_id+':'+s.model_id).join(',');
}

/* Same physical route selected by several preferences appears once. */
export function dedupeRoutes(preview) {
  const groups=Array.isArray(preview?.recommendations)&&preview.recommendations.length
    ?preview.recommendations
    :[{preference:preview?.quality_priority||'balanced',routes:Array.isArray(preview?.routes)?preview.routes:[]}];
  const byIdentity=new Map();
  for(const group of groups) {
    const selected=group.route?[group.route]:(group.routes||[]);
    for(const route of selected) {
      const id=routeIdentity(route);
      const entry=byIdentity.get(id)||{route,preferences:[]};
      if(!entry.preferences.includes(group.preference)) entry.preferences.push(group.preference);
      byIdentity.set(id,entry);
    }
  }
  return [...byIdentity.values()];
}

export function evidenceLabel(evidence) {
  if(!evidence)return '未知';
  const source=typeof evidence.source==='string'?evidence.source:'';
  if(source.startsWith('demo-assumed'))return '演示假设';
  if(evidence.configured_evidence_complete)return '历史质量代理';
  if(source)return '历史质量维度未核验（来源 '+source+'）';
  return '未知';
}

function evidenceComparisonHtml(route,preview,preference='balanced') {
  const full=preview?.candidate_model_evidence_by_plan_type?.[route.plan_type]||{};
  const byStructure=preview?.candidate_top3_by_preference_and_topology?.[preference]?.[route.plan_type];
  const legacy=preview?.candidate_top3_by_preference?.[preference];
  const preferred=byStructure||(legacy?.plan_type===route.plan_type?legacy:null);
  const shortlist=preferred?.candidates_by_task||null;
  const hasFull=Object.keys(full).length>0;
  if(!shortlist&&hasFull) {
    return '<p class="route-note">这条对照结构还没有独立的预算核验 Top 3。请在 V5.8.3 后重新规划；不能把完整模型池当作预算内前三名。</p>';
  }
  if(!shortlist)
    return '<p class="route-note">本次接口尚未返回该结构的预算内候选模型对比依据。</p>';
  return (route.steps||[]).map(step=>{
    const rows=shortlist[step.subtask_id]||[];
    if(!rows.length)return '';
    const audited=full[step.subtask_id];
    const compared=Array.isArray(audited)?audited.filter(row=>row.planning_status!=='excluded').length
      :preferred?.candidate_count_per_task?.[step.subtask_id]??null;
    return `<details class="route-analysis"><summary>${escapeHtml(step.subtask_id)} · 查看前 3 名模型的能力与费用</summary>
      ${candidateEvidenceTableHtml(rows,{selectedModelId:step.model_id,preference,comparedModelCount:compared,budgetVerified:true})}</details>`;
  }).join('');
}

/** The route's physical assignment must be visible BEFORE any candidate table. */
export function selectedRouteOverviewHtml(route) {
  if(!route?.steps?.length)return '<p class="route-note">尚无已分配模型。</p>';
  const used=[...new Set(route.steps.map(s=>s.model_id))];
  const toks=tokenSums(route);
  return `<div class="route-overview-card">
    <div class="route-overview-summary">
      <span>路线结构 <strong>${escapeHtml(route.plan_type==='split'?'Split · '+route.steps.length+' 步':'Direct · 1 步')}</strong></span>
      <span>采用模型 <strong>${escapeHtml(used.join('、'))}</strong></span>
      <span>总预计费用 <strong>${displayCost(route.estimated_total_cost_usd,route)}</strong></span>
      <span>Token 预测 <strong>${escapeHtml(toks.input)} / ${escapeHtml(toks.output)}</strong></span>
    </div>
    <div class="route-assignment-grid" aria-label="已选路线的模型分工">
      ${route.steps.map(s=>`<div class="route-assignment-item"><span>${escapeHtml(s.subtask_id)}</span><strong>${escapeHtml(s.model_id)}</strong><small data-i18n-skip>${escapeHtml(s.function||'')}</small></div>`).join('')}
    </div>
  </div>`;
}


const fmtToken = value => Number.isSafeInteger(value)&&value>=0
  ?value.toLocaleString('zh-CN'):'未提供';
const dimNames = {coding:'编程',math:'数学',reasoning:'推理',knowledge:'知识',
  agents:'工具代理',multilingual:'多语言',multimodal:'多模态',instruction_following:'指令遵循'};
const metricLabels = {
  verified_yjr_historical_lower80:'Model Evaluation 已核验历史质量下界',
  independent_same_protocol_observational:'独立同版研究分项下界（非最终答案质量）',
  unavailable:'无可比较质量分数'};

function structureStepTable(route) {
  if(!route?.steps?.length)return '';
  return `<div class="topology-steps-scroll" tabindex="0" role="region" aria-label="${route.plan_type==='split'?'Split':'Direct'} 逐任务模型 Token 和费用">
    <table class="topology-steps-table"><thead><tr><th>任务 / 模型</th><th>输入 Token</th><th>输出</th><th>预计费用</th></tr></thead><tbody>
      ${route.steps.map(s=>{
        const base=Number.isSafeInteger(s.base_input_tokens_est)?s.base_input_tokens_est:null;
        const transfer=Number.isSafeInteger(s.context_transfer_tokens_est)?s.context_transfer_tokens_est:null;
        const cost=s.estimated_step_cost_usd??s.base_task_cost_est_usd;
        return `<tr data-topology-step="${escapeHtml(s.subtask_id)}"><th scope="row"><strong>${escapeHtml(s.subtask_id)} · ${escapeHtml(s.model_id)}</strong>
            <small data-i18n-skip>${escapeHtml(s.function||'任务内容未返回')}</small>
            <small>所需能力：${escapeHtml((s.dimensions||[]).map(dim=>dimNames[dim]||dim).join('、')||'未标注')}</small>
            <small>依赖：${escapeHtml((s.depends_on||[]).join('、')||'无')}</small></th>
          <td>${fmtToken(s.input_tokens_est)}${base!==null&&transfer!==null?`<small>基础 ${fmtToken(base)} + 上游 ${fmtToken(transfer)}</small>`:''}</td>
          <td>${fmtToken(s.output_tokens_est)}</td>
          <td>${typeof cost==='number'?displayCost(cost,route):'未提供'}</td></tr>`;
      }).join('')}
    </tbody></table></div>`;
}

function structureEvidenceLabel(item) {
  const metric=item?.ranking_evidence;
  if(!metric)return '尚无完整质量比较元数据；不能直接据此判断答案质量。';
  const kind=metric.quality_metric_basis||'unavailable';
  if(kind==='estimated_planning_proxy'&&Number.isFinite(metric.quality_metric_value))
    return `规划分（含估计）：${(metric.quality_metric_value*100).toFixed(1)}/100（不是答案正确率）`;
  if(metric.quality_metric_value===null||metric.quality_metric_value===undefined) {
    const observed=metric.partial_same_protocol_observed_dimensions;
    const total=metric.partial_total_required_dimensions;
    if(Number.isInteger(observed)&&Number.isInteger(total)&&observed>0&&total>observed)
      return `本结构已观测 ${observed}/${total} 项任务相关独立分项，但尚无完整质量比较分数；未测维度不会按零分或满分估算，不能据此断言答案质量。`;
    return '本结构缺少整条路线可比较的质量分数；不会将未知质量当作零或认证通过。';
  }
  return `${metricLabels[kind]||'同尺度研究指标'}：${Number(metric.quality_metric_value).toFixed(2)}（仅供规划，不是答案正确率）`;
}

function splitGenerationNote(preview) {
  const tasks=preview?.task_plan?.subtasks||[];
  const planner=preview?.planning_diagnostics?.llm_applied?'LLM':'ML';
  if(tasks.length<2)return 'Split 仅当 ML 实际生成至少两个子任务且满足约束时参与比较；本次请查看其可行性说明。';
  const edges=tasks.flatMap(s=>(s.depends_on||[]).map(parent=>`${parent}→${s.subtask_id}`));
  return `为什么存在 Split：${planner} 为当前任务生成 ${tasks.length} 个可独立分配模型的子任务`+
    `；原始依赖 ${edges.length?edges.join('、'):'各任务无已声明的前置依赖'}。`+
    `它是 ${planner} 的候选结构，不代表拆分一定更便宜或最终答案更准确。`;
}

/** The best Direct and Split model allocations are recalculated *per strategy*.
 * Display the winning topology alongside its unselected alternative, including
 * the actual token ledger; never pretend that an unexecuted plan has answers. */
export function topologyComparisonHtml(preview, preference='balanced', {activeTopology='auto',selectionMode='strategy'}={}) {
  const data=preview?.topology_comparison_by_preference?.[preference];
  if(!data?.structures)return `<section class="topology-comparison-section" data-route-section="topology"><div class="flow-section-heading"><h2>② Direct 与 Split 方案对比</h2></div><p class="route-note">这条旧规划没有保存两种结构的独立结果；请重新提交任务，不能从历史卡片推断 Split。</p></section>`;
  const selectedRoute=preferenceRoute(preview,preference);
  const current=resolveDisplayRoute(preview,preference,activeTopology);
  const manual=selectionMode==='structure'&&current.source==='manual_structure_preview';
  const names={direct:'Direct · 一步完成',split:'Split · 分步分工'};
  const cards=['direct','split'].map(kind=>{
    const item=data.structures[kind]||{};
    const route=item.route;
    const selected=current.route?.plan_type===kind;
    const recommended=item.is_selected===true;
    const title=names[kind];
    if(item.status!=='feasible'||!route){
      return `<article class="route-overview-card topology-alternative topology-unavailable" data-topology="${kind}">
        <strong>${title} · 不可行或未生成</strong>
        <p class="route-note">${escapeHtml(item.reason||'当前无可行路线。')}</p>
        ${item.reason_code?`<small>原因：${escapeHtml(item.reason_code)}</small>`:''}
      </article>`;
    }
    const score=item.verified_quality_task_count??0;
    const n=item.total_task_count??route.steps?.length??0;
    const sums=tokenSums(route);
    const transferred=Number.isSafeInteger(route.total_context_transfer_tokens_est)
      ?route.total_context_transfer_tokens_est:
      route.steps.every(s=>Number.isSafeInteger(s.context_transfer_tokens_est))
        ?route.steps.reduce((a,s)=>a+s.context_transfer_tokens_est,0):null;
    return `<article class="route-overview-card topology-alternative ${selected?'topology-picked':''}"
        data-topology="${kind}" data-selected="${selected}" aria-label="${title} ${selected?(manual?'正在预览':'当前策略推荐'):'可行备选'}">
      <div class="topology-card-head"><strong>${title}</strong><span class="badge ${selected?'badge-blue':''}">${selected?(manual?'手动选择':'当前方案'):recommended?'策略推荐':'可选方案'}</span></div>
      <div class="topology-main-price">${displayCost(route.estimated_total_cost_usd,route)} <small>预计总费用 · ${currencyCode()}</small></div>
      <div class="route-overview-summary topology-summary">
        <span>输入 Token <strong>${sums.known?fmtToken(sums.input):'未提供'}</strong></span>
        <span>输出 Token <strong>${sums.known?fmtToken(sums.output):'未提供'}</strong></span>
        <span>上游传递 Token <strong>${fmtToken(transferred)}</strong></span>
        <span>完整历史质量覆盖 <strong>${fmtToken(score)} / ${fmtToken(n)}</strong></span>
        <span>同版独立分项完整覆盖 <strong>${fmtToken(item.same_protocol_complete_task_count??0)} / ${fmtToken(n)}</strong></span>
      </div>
      <span class="badge topology-evidence-compact" title="${escapeHtml(structureEvidenceLabel(item))}" aria-label="${escapeHtml(structureEvidenceLabel(item))}">质量待核验</span>
      ${structureStepTable(route)}
      <button type="button" class="btn ${selected?'btn-primary':'btn-soft'} topology-select" data-select-topology="${kind}"
        aria-pressed="${selected&&manual}" aria-label="查看${kind==='direct'?'Direct':'Split'}结构的 DAG、Token 与 Top 3">
        ${selected?'当前方案':'选用此结构'}
      </button>
    </article>`;
  }).join('');
  const d=data.structures.direct?.route;
  const sp=data.structures.split?.route;
  let delta='';
  if(d&&sp&&typeof d.estimated_total_cost_usd==='number'&&typeof sp.estimated_total_cost_usd==='number'){
    const diff=sp.estimated_total_cost_usd-d.estimated_total_cost_usd;
    const ds=tokenSums(d),ss=tokenSums(sp);
    const state=diff>0?'高于':diff<0?'低于':'等于';
    const relative=diff!==0&&d.estimated_total_cost_usd>0
      ?`，约为 Direct 的 ${(sp.estimated_total_cost_usd/d.estimated_total_cost_usd).toFixed(2)} 倍`:'';
    delta=`Split 预计总费用${state} Direct ${displayCost(Math.abs(diff),sp)}${relative}；`+
      `Direct 预计输入/输出 ${fmtToken(ds.input)}/${fmtToken(ds.output)}，Split 预计 ${fmtToken(ss.input)}/${fmtToken(ss.output)} Token。`;
  }
  const consistency=selectedRoute?.plan_type===data.selected_plan_type?'':
    '<p class="route-note">提示：已推荐路线与结构比较的选择标识不一致，请刷新规划后核对。</p>';
  return `<section class="topology-comparison-section" data-route-section="topology" data-comparison-preference="${escapeHtml(preference)}" aria-label="当前策略 Direct 与 Split 独立比较">
    <div class="flow-section-heading"><h2>② Direct 与 Split 方案对比</h2>
      <span class="badge">${escapeHtml(preferenceNames[preference]||preference)}排序依据</span></div>
    <p class="topology-selection-summary">${manual
      ?'您已手动选择 '+(current.route.plan_type==='split'?'Split':'Direct')+' 作为当前规划方案，正在与 '+(current.route.plan_type==='split'?'Direct':'Split')+' 进行对比。'
      :'当前规划采用 '+(current.route?.plan_type==='split'?'Split':'Direct')+'，正在与 '+(current.route?.plan_type==='split'?'Direct':'Split')+' 进行对比。'}</p>
    <div class="topology-comparison-grid">${cards}</div>
    ${consistency}
  </section>`;
}

function tokenSums(route) {
  return (route.steps||[]).reduce((sums,s)=>({
    input:sums.input+(Number.isSafeInteger(s.input_tokens_est)?s.input_tokens_est:0),
    output:sums.output+(Number.isSafeInteger(s.output_tokens_est)?s.output_tokens_est:0),
    known:sums.known&&Number.isSafeInteger(s.input_tokens_est)&&Number.isSafeInteger(s.output_tokens_est)
  }),{input:0,output:0,known:true});
}

function safeDagHtml(steps,{phase='preview',showMatrix=true}={}) {
  try { return dagHtml(buildDag(steps,{phase}),{phase,showMatrix}); }
  catch(error) {return `<p class="run-error">DAG 无法显示：${escapeHtml(error.message)}</p>`;}
}

function planOverview(preview, selected) {
  const plan=preview?.task_plan;
  if(!plan || (plan.request_id && plan.request_id!==preview.request_id))return '<p class="route-note">ML 原始任务拆分尚未返回；当前采用路线以 Optimization 规划为准。</p>';
  const planned=taskPlanSteps(plan);
  if(!planned.length)return '';
  const split=Array.isArray(plan.subtasks)&&plan.subtasks.length>0;
  const diagnostics=preview?.planning_diagnostics;
  const semantic=diagnostics?.source==='local_llm_semantic_planner';
  const source=semantic?'LLM 语义规划 + ML 分类':diagnostics?.rule_fallback_applied===true?'ML 规则补全':'ML 原始提案';
  const missing=diagnostics?.missing_inputs||[];
  return `<details class="ly-plan-section ly-original-plan">
    <summary>${semantic?'LLM 语义任务计划':`附：ML 原始${split?'Split 拆分':'Direct'}任务图（不随所选策略变化）`}</summary>
    ${semantic?`<p class="route-note"><span>${source}</span> · <span data-i18n-skip>${escapeHtml(diagnostics.model)}</span></p><p class="route-note">任务计划尚未执行；Optimization 独立比较 Direct 与 Split。</p>`:`<p class="route-note">${source}，共 ${planned.length} 步；该图是 ML 的原始提案，和上方“③ 当前采用的 DAG”不同。实际采用路线以当前选中策略为准。</p>`}
    ${missing.length?`<p class="route-note"><span>执行前需补充</span>：<span data-i18n-skip>${escapeHtml(missing.join('；'))}</span></p>`:''}
    ${safeDagHtml(planned,{showMatrix:false})}
  </details>`;
}

/* Honest notes about what this system can and cannot answer. */
export function taskCapabilityNotes(prompt) {
  const text=String(prompt||'');
  const notes=[];
  if(/价格|多少钱|报价|花费|费用|买|最低/.test(text))
    notes.push('当前系统未接入实时商品价格或外部报价数据，不能确定最低实际购买金额；任何课程 Mock 输出都不代表真实价格。');
  notes.push('本页展示的是任务拆分、候选筛选、Token 预测与路由依据，不是已交付答案。');
  return notes;
}

function advantageLine(route,preferences,others) {
  if(route.plan_type==='direct')
    return '整体上下文一次传递，无中间结果合并开销';
  return '按任务依赖拆分执行，独立子任务可并行，便于逐步控制输出';
}

function limitationLines(route,others,preview) {
  const lines=[];
  if(preview?.planning_only!==true&&(preview?.callable_model_count??0)<=1)
    lines.push('当前仅一个已配置可调用模型，候选有限；偏好相同时排序结果可能相同。');
  if(route.quality_evidence_status==='estimated')
    lines.push('规划分包含估计值，不代表最终答案准确率。');
  else if(route.quality_evidence_status!=='configured')
    lines.push('部分能力维度缺少历史质量证据，本次排序不能声称质量优势。');
  if(route.plan_type==='split')
    lines.push('拆分执行需要传递上游输出并重新计数，可能产生额外上下文 Token。');
  else
    lines.push('长复杂任务整体处理时，输出上限与上下文占用可能更高。');
  return lines;
}

function differenceLines(route,others) {
  const lines=[];
  const other=others.find(o=>o.route!==route);
  if(!other)return ['当前没有其他可行路线可供比较，证据不足时不虚构差异。'];
  const a=tokenSums(route),b=tokenSums(other.route);
  lines.push(`与「${other.route.label}」相比：本路线 ${route.plan_type==='direct'?'单步直接完成':(route.steps.length+' 步拆分')}，预计输入 ${a.input} / 输出 ${a.output} Token；对方预计输入 ${b.input} / 输出 ${b.output} Token。`);
  if(route.cost_basis!=='local_compute_unpriced'&&other.route.cost_basis!=='local_compute_unpriced'&&typeof route.estimated_total_cost_usd==='number'&&typeof other.route.estimated_total_cost_usd==='number')
    lines.push(`预计费用差：${displayCost(Math.abs(route.estimated_total_cost_usd-other.route.estimated_total_cost_usd))}（均为预测值，不是实测节省）。`);
  return lines;
}

export function routeAnalysisHtml(route,{preferences=[],others=[],preview=null,prompt=''}={}) {
  const sums=tokenSums(route);
  const dag=safeDagHtml(route.steps);
  const notes=taskCapabilityNotes(prompt);
  return `<div class="route-analysis-body">
    <p class="route-analysis-tag">路线分析 · 未执行 · 不代表已交付答案</p>
    <div class="analysis-grid">
      <p><b>任务模式</b> ${route.plan_type==='direct'?'Direct · 单步直接完成':'Split · '+route.steps.length+' 步拆分'} · 分配模型 ${escapeHtml([...new Set(route.steps.map(s=>s.model_id))].join('、')||'未知')}</p>
      <p><b>预计 Token</b> 输入 ${escapeHtml(sums.input)} / 输出 ${escapeHtml(sums.output)}</p>
      <p><b>费用</b> ${displayCost(route.estimated_total_cost_usd,route)}</p>
    </div>
    <h4>模型分工与依赖</h4>
    ${route.steps.map(s=>`<p class="route-step-line"><b>${escapeHtml(s.subtask_id)}</b> → ${escapeHtml(s.model_id)} · ${escapeHtml(s.function||'')} · 依赖 ${escapeHtml(s.depends_on.join('、')||'无')} · 预计 ${escapeHtml(s.input_tokens_est??'—')}/${escapeHtml(s.output_tokens_est??'—')} Token</p>`).join('')}
    ${dag}
    <h4>质量与能力证据</h4>
    ${(route.steps||[]).flatMap(s=>(s.quality_evidence||[]).map(q=>`<p class="route-note">${escapeHtml(s.subtask_id)} · ${escapeHtml(q.dimension)}：${escapeHtml(evidenceLabel(q))}${q.score!==null&&q.score!==undefined?`（历史分 ${escapeHtml(q.score)}）`:''} ${q.configured_evidence_complete?'':` · 门槛 ${escapeHtml(q.minimum??'未配置')} · 不参与本次质量排序`}</p>`)).join('')||'<p class="route-note">当前任务无可用质量证据。</p>'}
    ${preview?.planning_only===true?`<h4>各子任务的模型能力与费用对比</h4>${evidenceComparisonHtml(route,preview,preferences[0]||'balanced')}`:''}
    <h4>为什么推荐</h4>
    <p class="route-note">${escapeHtml(advantageLine(route,preferences,others))}</p>
    <h4>局限</h4>
    ${limitationLines(route,others,preview).map(l=>`<p class="route-note">${escapeHtml(l)}</p>`).join('')}
    <h4>与其他路线的差异</h4>
    ${differenceLines(route,others).map(l=>`<p class="route-note">${escapeHtml(l)}</p>`).join('')}
    <h4>能力边界</h4>
    ${notes.map(n=>`<p class="route-note">${escapeHtml(n)}</p>`).join('')}
  </div>`;
}

function qualitySummary(route) {
  if(typeof route.estimated_quality!=='number')return '<p class="route-note">质量证据不足，未参与质量排序。</p>';
  const pct=(route.estimated_quality*100).toFixed(1)+'%';
  const label=route.quality_evidence_status==='estimated'?`规划分（含估计）：${(route.estimated_quality*100).toFixed(1)}/100（不是答案正确率）`:route.quality_evidence_status==='configured'
    ?`历史质量代理 ${pct}（不是答案正确率）`
    :'质量证据不完整，数值仅为情景假设';
  return `<p class="route-note">${escapeHtml(label)}</p>`;
}

export function routeCardHtml(route,{preferences=[],phase='preview',others=[],preview=null,prompt=''}={}) {
  const plan=route.plan_type==='direct'?'Direct · 单模型直接完成':'Split · 多步分工';
  const shared=preferences.map(p=>preferenceNames[p]||p).join(' / ');
  const sharedBadge=preferences.length>1
    ?`<span class="badge badge-blue">同时属于${escapeHtml(shared)}推荐</span>`:'';
  const cost=displayCost(route.estimated_total_cost_usd,route);
  const tokens=typeof route.estimated_total_tokens==='number'
    ?escapeHtml(route.estimated_total_tokens.toLocaleString('zh-CN'))+' Token':'—';
  const sums=tokenSums(route);
  return `<article class="route-card-formal" data-identity="${escapeHtml(routeIdentity(route))}">
    <header class="route-head">
      <strong>${escapeHtml(route.label||'路线')}</strong>
      <span class="badge">${plan}</span>
      <span class="badge badge-success">已配置候选 · ${escapeHtml([...new Set(route.steps.map(s=>s.model_id))].join(' / ')||'未知')}</span>
      ${sharedBadge}
    </header>
    <p class="route-advantage">${escapeHtml(advantageLine(route,preferences,[]))}</p>
    <div class="route-metrics">
      <span>模型分工 <b>${escapeHtml(route.steps.map(s=>s.subtask_id+'→'+s.model_id).join(' · '))}</b></span>
      <span>预计 Token <b>输入 ${escapeHtml(sums.input)} / 输出 ${escapeHtml(sums.output)}</b></span>
      <span>完整预计费用 <b>${cost}</b></span>
      <span>质量证据 <b>${escapeHtml(route.quality_evidence_status==='estimated'?'规划分已补齐（含估计）':route.quality_evidence_status==='configured'?'已配置':'不完整')}</b></span>
    </div>
    ${qualitySummary(route)}
    <div class="physical-step-list" aria-label="本路线全部子任务的模型与预测 Token">
      ${(route.steps||[]).map(s=>`<div class="physical-step-item"><strong>${escapeHtml(s.subtask_id)} · ${escapeHtml(s.model_id)}</strong>
        <span data-i18n-skip>${escapeHtml(s.function||'任务说明未返回')}</span><small>依赖 ${escapeHtml((s.depends_on||[]).join('、')||'无')} · 预测输入 ${escapeHtml(s.input_tokens_est??'未知')} / 输出 ${escapeHtml(s.output_tokens_est??'未知')} Token</small></div>`).join('')}
    </div>
    <details class="route-analysis" data-route-analysis="${escapeHtml(routeIdentity(route))}">
      <summary>查看路线分析 / 局限 / 与其他方案差异</summary>
      ${routeAnalysisHtml(route,{preferences,others,preview,prompt,phase})}
      <p class="route-note">费用为预测值；规划、汇总、上下文与重试另计 ${escapeHtml(typeof route.overhead_cost_est_usd==='number'?displayCost(route.overhead_cost_est_usd):'未知')}。</p>
    </details>
  </article>`;
}

function usdText(value,basis) {
  return displayCost(value,basis);
}
function tokenTotal(route) {
  const sums=tokenSums(route);
  return sums.input+sums.output;
}
function comparativeNote(route, baseline) {
  if (!route) return '当前条件下无可行路线';
  if (!baseline || routeSignature(route)===routeSignature(baseline)) return '与其他偏好相同的物理路线，不能据此声称不同优化效果。';
  const delta=route.estimated_total_cost_usd-baseline.estimated_total_cost_usd;
  const tokenDelta=tokenTotal(route)-tokenTotal(baseline);
  const change=(route.cost_basis==='local_compute_unpriced'||baseline.cost_basis==='local_compute_unpriced')?'本地费用未核算':Number.isFinite(delta)?`${usdText(Math.abs(delta))} ${delta>0?'更高':delta<0?'更低':'相同'}`:'费用不可比较';
  return `相对省钱方案：${route.plan_type==='direct'?'Direct':'Split '+route.steps.length+' 步'}，预计 Token ${tokenDelta>=0?'+':''}${tokenDelta}，${change}（预测值）。`;
}

function sameStrategyNotice(preview) {
  const b=preferenceRoute(preview,'balanced'),q=preferenceRoute(preview,'quality_first');
  if(!b||!q||routeSignature(b)!==routeSignature(q))return '';
  const bm=preview?.topology_comparison_by_preference?.balanced?.structures?.[b.plan_type]?.ranking_evidence;
  const qm=preview?.topology_comparison_by_preference?.quality_first?.structures?.[q.plan_type]?.ranking_evidence;
  const unknown=(bm?.quality_metric_value==null&&qm?.quality_metric_value==null);
  return `<p class="route-note strategy-same-warning">${unknown
    ?'均衡推荐与质量优先目前同路线：本次缺少结构间完整同尺度质量分数。均衡按费用决胜；质量优先可能使用同协议局部分项选择模型，但不能把缺失能力当作已验证。'
    :'均衡推荐与质量优先目前同路线：两者的排序目标不同，但本次现有证据与能力约束恰好得出相同选择；不应强行拆成不同路线。'}</p>`;
}

/** Always display three *strategy lenses*; never fabricate three distinct routes.
 * When the backend only has one physical route, all three cards disclose that.
 * Selection changes quality_priority in a new formal V1.0 request at run time. */
export function routesPanelHtml(preview,{phase='preview',prompt='',selectedPreference='balanced',selectedTopology='auto',selectionMode='strategy'}={}) {
  preview=materialDisplayCopy(preview);prompt=displayMaterialText(prompt);
  if(preview?.routing_view_version!=='1.0'||!Array.isArray(preview.routes))
    return '<div class="route-empty">路线服务尚未返回结果。</div>';
  const planOnly=preview.planning_only===true;
  const available=STRATEGIES.map(strategy=>({strategy,
    route:preferenceRoute(preview,strategy.key)}));
  const display=planOnly?resolveDisplayRoute(preview,selectedPreference,selectedTopology):
    resolveDisplayRoute(preview,selectedPreference,'auto');
  const selected=display.route;
  const manual=planOnly&&selectionMode==='structure'&&display.source==='manual_structure_preview';
  const allSame=!!available[0]?.route&&available.every(({route})=>routeSignature(route)===routeSignature(available[0].route));
  const firstSeen=new Map();
  const groups=available.map(({strategy,route},index)=>{
    const key=strategy.key;
    const checked=selectionMode==='strategy'&&selectedPreference===key;
    const identity=route?routeSignature(route):null;
    const sameAs=identity?firstSeen.get(identity):null;
    if(identity&&!firstSeen.has(identity))firstSeen.set(identity,strategy.short);
    const totals=route?tokenSums(route):null;
    const objective=(route?.quality_evidence_status==='estimated'?estimatedObjectives:preferenceObjectives)[key];
    return `<article class="strategy-card ${checked?'is-selected':''}" data-strategy="${key}">
      <div class="strategy-top"><h3>${strategy.name}</h3>${checked?'<span class="badge badge-blue">已选</span>':''}</div>
      ${route&&planOnly&&sameAs?`<div class="strategy-shared-route"><strong>与其他策略选中同一路线</strong>
          <p>与${escapeHtml(sameAs)}同路；${escapeHtml(objective||'当前无额外质量证据')}。</p>
        </div>`:''}
      <p class="route-note strategy-objective">${escapeHtml(objective)}</p>
      ${route?`<div class="strategy-price">${usdText(route.estimated_total_cost_usd,route)}
          <small>${route.cost_basis==='local_compute_unpriced'?'本地计算费用未核算':planOnly?'历史单价估算 · '+currencyCode():'预计费用 · '+currencyCode()}</small></div>
        <div class="strategy-stats">
          <span>结构 <b>${route.plan_type==='split'?'Split · '+route.steps.length+' 步':'Direct'}</b></span>
          <span>预计 Token <b>${totals.known?totals.input+' / '+totals.output:'—'}</b></span>
        </div>
        <div class="strategy-steps" aria-label="${strategy.name} 模型和 Token">
          ${route.steps.map(s=>`<div class="strategy-mini-step">
            <strong>${escapeHtml(s.subtask_id)}</strong><span>${escapeHtml(s.model_id)}</span>
            <span class="mini-tokens">${escapeHtml(s.input_tokens_est??'—')} / ${escapeHtml(s.output_tokens_est??'—')}</span>
          </div>`).join('')}
        </div>
        ${route.quality_evidence_status==='estimated'?'<span class="strategy-duplicate">规划分已补齐（含估计）</span>':planOnly&&route.planning_status!=='verified'?'<span class="strategy-duplicate">部分维度质量待核验</span>':''}`:
        `<div class="strategy-no-route">暂无可行路线</div>`}
      ${route?`<button class="btn ${checked?'btn-primary':'btn-soft'} strategy-select" type="button" data-select-preference="${key}" aria-pressed="${checked}">
        ${checked?'当前策略':'按此策略查看'}</button>`:'<button class="btn" disabled>不可选择</button>'}
    </article>`;
  }).join('');
  const catalog=Array.isArray(preview.reference_model_pool)?preview.reference_model_pool:[];
  const referencePrices=catalog.length?`<section class="reference-model-prices"><h3>Model Evaluation 模型池 · 价格参考</h3>
    <div class="reference-model-grid">${catalog.map(m=>`<div class="reference-model-row">
      <strong>${escapeHtml(m.model_id)}</strong><span>输入 ${displayPerMillion(m.input_usd_per_1m)} / 输出 ${displayPerMillion(m.output_usd_per_1m)} · 每百万 Token${m.price_date&&m.price_date!=='unknown'?' · '+escapeHtml(m.price_date):''}</span>
    </div>`).join('')}</div><div class="reference-model-caption">参考价格，不代表该模型已接入本次执行</div></section>`:'';
  const predicted=preview.prediction_model_count;
  const priced=preview.planning_model_count;
  const modelCounts=planOnly&&Number.isInteger(predicted)&&Number.isInteger(priced)&&predicted>=priced
    ?`${priced} 个有价优化候选 · ${predicted} 个预测模型 · ${predicted-priced} 个无价模型已排除`
    :planOnly?`${priced??'—'} 个规划候选模型`:`${preview.callable_model_count??'—'} 个执行模型`;
  return `<section class="formal-routes concise-routes" data-active-preference="${escapeHtml(selectedPreference)}" data-active-plan="${escapeHtml(selected?.plan_type||'none')}"
     data-active-topology="${escapeHtml(manual?selectedTopology:'auto')}" data-selection-mode="${escapeHtml(selectionMode)}">
    <section class="comparison-section" data-route-section="strategies">
      <div class="flow-section-heading"><h2>① 三种策略总览</h2>
        <span class="badge">${dedupeRoutes(preview).length} 条已推荐路线</span><span class="badge model-pool-counts">${escapeHtml(modelCounts)}</span></div>
      <div class="strategy-grid" role="group" aria-label="路线策略对比">${groups}</div>
    </section>
    ${preview?.planning_diagnostics?.llm_applied?planOverview(preview,selected):''}
    ${preview?.planning_diagnostics?.planner_status==='fallback'?`<p class="route-note">${preview.planning_diagnostics.fallback_reason_code==='PLAN_VALIDATION_FAILED'?'LLM 任务计划未通过校验，本次沿用 ML 计划。':preview.planning_diagnostics.fallback_reason_code==='LOCAL_PLANNER_UNAVAILABLE'?'本地 LLM 暂不可用，本次沿用 ML 计划。':'LLM 规划暂不可用，本次沿用 ML 任务计划。'}</p>`:''}
    ${planOnly?'':(referenceQuotesHtml(preview,selected)||referencePrices)}
    ${planOnly?topologyComparisonHtml(preview,selectedPreference,{activeTopology:manual?selectedTopology:'auto',selectionMode:manual?'structure':'strategy'}):''}
    ${selected?`<section class="selected-route-detail" data-route-section="dag" data-selected-dag="${escapeHtml(selectedPreference)}" data-dag-plan="${escapeHtml(selected.plan_type)}">
      <div class="flow-section-heading"><h2>${planOnly?'③ 当前查看的 DAG · 模型与 Token':'② 所选方案 DAG'}</h2>
        <span class="badge">${selected.plan_type==='split'?'Split · '+selected.steps.length+' 步':'Direct'}${manual?' · 手动预览':''}</span></div>
      ${selectedRouteOverviewHtml(selected)}
      ${safeDagHtml(selected.steps,{phase,showMatrix:true})}
    </section>
    ${planOnly?`<section class="route-top3-section" data-route-section="top3" data-selected-top3="${escapeHtml(selectedPreference)}">
      <div class="flow-section-heading"><h2>④ 当前查看路线 · 各 Task 的 Top 3 模型</h2><span class="badge">${manual?'手动预览':'策略推荐'} · ${escapeHtml(preferenceNames[selectedPreference]||selectedPreference)}依据</span></div>
      ${evidenceComparisonHtml(selected,preview,selectedPreference)}
    </section>`:''}`:''}
  </section>`;
}
