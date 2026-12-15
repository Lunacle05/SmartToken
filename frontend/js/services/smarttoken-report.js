/* Reports built from the formal preview / run records. No fabricated metrics. */
import {displayMaterialText,materialDisplayCopy} from '../core/material-display.js';
import {makeId} from '../core/utils.js';
import {dedupeRoutes,taskCapabilityNotes} from '../core/formal-routes.js';
import {buildDag,dagText,latestTaskSteps,taskPlanSteps} from '../core/dag.js';
import {preferenceRoute,routeSignature,routeMatchesExecution,resolveDisplayRoute,STRATEGIES} from '../core/route-choice.js';
import {displayCost} from '../core/cost-display.js';
import {materialProvenance} from '../core/material-provenance.js';

function routeSnapshot(route) {
  return {plan_type:route.plan_type,label:route.label,cost_basis:route.cost_basis||null,
    planning_only:route.planning_only===true,
    planning_status:route.planning_status??null,
    token_basis:route.token_basis??null,
    estimated_total_cost_usd:route.estimated_total_cost_usd??null,
    estimated_total_tokens:route.estimated_total_tokens??null,
    total_input_tokens_est:route.total_input_tokens_est??null,
    total_output_tokens_est:route.total_output_tokens_est??null,
    total_context_transfer_tokens_est:route.total_context_transfer_tokens_est??null,
    ranking_evidence:route.ranking_evidence??null,
    estimated_quality:route.estimated_quality??null,
    quality_evidence_status:route.quality_evidence_status??null,
    quality_definition:route.quality_definition??null,
    steps:(route.steps||[]).map(s=>({
      subtask_id:s.subtask_id,model_id:s.model_id,function:s.function,
      dimensions:s.dimensions||[],depends_on:s.depends_on||[],input_refs:s.input_refs||[],
      input_tokens_est:s.input_tokens_est??null,output_tokens_est:s.output_tokens_est??null,
      base_input_tokens_est:s.base_input_tokens_est??null,
      context_transfer_tokens_est:s.context_transfer_tokens_est??null,
      context_cost_est_usd:s.context_cost_est_usd??null,
      estimated_step_cost_usd:s.estimated_step_cost_usd??s.base_task_cost_est_usd??null,
      base_task_cost_est_usd:s.base_task_cost_est_usd??null,
      planning_quality_status:s.planning_quality_status??null,
      missing_quality_dimensions:s.missing_quality_dimensions||[],
      quality_evidence:s.quality_evidence||[],
      planning_scores:s.planning_scores||{},
      planning_score_protocol:s.planning_score_protocol??null,
      planning_score_complete:s.planning_score_complete===true,
      planning_score_is_heuristic:s.planning_score_is_heuristic===true,
      planning_score_estimated_dimensions:s.planning_score_estimated_dimensions||[],
      price_date:s.price_date??null})),
    auxiliary_calls:(route.auxiliary_calls||[]).map(c=>({role:c.role,model_id:c.model_id,
      input_tokens_est:c.input_tokens_est??null,output_tokens_est:c.output_tokens_est??null,
      cost_est_usd:c.cost_est_usd??null}))};
}

function describeDag(steps,{phase='preview'}={}) {
  if(!steps?.length)return null;
  try{return dagText(buildDag(steps,{phase}),{phase});}
  catch(error){return '依赖图校验失败：'+error.message;}
}

function routesSummary(preview) {
  return dedupeRoutes(preview).map(({route,preferences})=>({
    ...routeSnapshot(route),preferences,
    dag_text:describeDag(route.steps)}));
}

const emptyMetrics={baselineTokens:null,optimizedTokens:null,baselineQuality:null,
  optimizedQuality:null,evaluatedSamples:null,qualityUnit:null};

function chatContext(session) {
  const messages=(session.messages||[]).map(({id,role,content,createdAt})=>({id,role,content:displayMaterialText(content),createdAt}));
  const lastUser=messages.findLastIndex(m=>m.role==='user');
  const assistant=messages.slice(lastUser+1).find(m=>m.role==='assistant');
  return {session:{id:session.id,title:session.title,createdAt:session.createdAt,
    updatedAt:session.updatedAt,messages},assistant_message_id:assistant?.id||null};
}

function understanding(preview,prompt) {
  const top=preview?.routes?.[0];
  const ly=preview?.task_plan?.request_id===preview?.request_id?preview.task_plan:null;
  const planned=taskPlanSteps(ly);
  const split=Array.isArray(ly?.subtasks)&&ly.subtasks.length>0;
  const planner=preview?.planning_diagnostics?.source==='local_llm_semantic_planner'?'LLM':'ML';
  const steps=planned.length?planned:top?.steps||[];
  return {
    task_summary:String(prompt||'').slice(0,120),
    dimensions:[...new Set(steps.flatMap(s=>s.dimensions||[]))],
    plan_type:planned.length?(split?'split':'direct'):top?.plan_type||null,
    plan_shape:planned.length?(split?`${planner} 提议 ${planned.length} 个子任务（Optimization 仍可选择 Direct）`:`${planner} 返回 Direct`):
      top?.plan_type==='direct'?'Direct · 单步':top?`${top.steps.length} 步拆分（来自路由，无独立 ML 计划）`:'未知',
    dag_text:describeDag(steps)
  };
}

function reportCandidateAudits(preview) {
  const audit=preview.candidate_model_evidence_by_plan_type||{};
  const wanted=new Map();
  function include(shortlist) {
    if(!shortlist?.plan_type||!shortlist.candidates_by_task)return;
    for(const [task,rows] of Object.entries(shortlist.candidates_by_task)) {
      const key=shortlist.plan_type+':'+task;
      const ids=wanted.get(key)||new Set();
      for(const row of rows||[])if(row?.model_id)ids.add(row.model_id);
      wanted.set(key,ids);
    }
  }
  for(const shortlist of Object.values(preview.candidate_top3_by_preference||{}))include(shortlist);
  for(const structures of Object.values(preview.candidate_top3_by_preference_and_topology||{}))
    for(const shortlist of Object.values(structures||{}))include(shortlist);
  // Keep all legacy audits when the backend provided no vetted shortlists.
  // Modern reports preserve exact evidence for every candidate exposed under
  // any preference/structure; the full fifty-model audit stays in the API.
  return Object.fromEntries(Object.entries(audit).map(([topology,tasks])=>[topology,
    Object.fromEntries(Object.entries(tasks).map(([task,rows])=>{
      const ids=wanted.get(topology+':'+task);
      return [task,ids&&Array.isArray(rows)?rows.filter(row=>ids.has(row.model_id)):rows];
    }))]));
}

function optimization(preview) {
  const unique=preview?dedupeRoutes(preview):[];
  const completedScores=unique.some(({route})=>route.quality_evidence_status==='estimated');
  const callable=preview?.callable_model_count??0;
  if (preview?.planning_only===true) return {
    planning_only:true,
    planning_model_count:preview.planning_model_count??0,
    prediction_model_count:preview.prediction_model_count??null,
    callable_model:'只进行离线任务规划；不调用候选模型 API',
    candidate_note:completedScores?'规划分已补齐（含估计）':'质量缺失的规划保留待核验；质量优先与均衡的目标不同，但可能因证据不足而回退至费用排序。',
    routes:unique.map(({route,preferences})=>({...routeSnapshot(route),preferences})),
    candidate_model_evidence_by_plan_type:reportCandidateAudits(preview),
    candidate_audit_scope:'all_displayed_strategy_and_topology_shortlists',
    candidate_top3_by_preference:preview.candidate_top3_by_preference||{},
    candidate_top3_by_preference_and_topology:preview.candidate_top3_by_preference_and_topology||{},
    topology_comparison_by_preference:preview.topology_comparison_by_preference||{},
    independent_model_evidence_protocol:preview.independent_model_evidence_protocol??null,
    official_model_evidence_matrix:preview.official_model_evidence_matrix||[],
    official_raw_benchmark_policy:'官网原始基准保留原单位，未校准为 Model Evaluation 八维质量评分，不作为门槛通过依据。',
    ranking_basis:completedScores?'省钱优先最低预计费用；质量优先较高规划分；均衡平衡两者。规划分包含估计值，实际能力和上下文约束独立生效；自动模式不设预算上限。':'Optimization 先排除能力、上下文及预算不满足者。省钱取最低完整预计费用；均衡只在完整同尺度评分可比时寻找归一化成本/质量折中点，否则按费用排序；质量优先先比较可核验评分层级、在固定结构内比较同维度独立观测（研究性），不能把未测维度当作零或满分。Direct/Split 最终答案质量未经实测。不同来源不混算；Token 是 DL 代理预测。',
    differences:unique.length>1?['各偏好根据有效能力证据及预算选择方案。']:['当前证据与约束下可能得到同一规划。']
  };
  return {
    callable_model:callable===1?`${[...new Set((preview?.routes||[]).flatMap(r=>(r.steps||[]).map(s=>s.model_id)))].join(' / ')||'未知'}（当前唯一已配置可调用模型）`:`${callable} 个已配置可调用模型`,
    candidate_note:callable<=1?'当前仅一个可执行模型；偏好相同时排序结果一致，属于候选有限，不是质量差异。':null,
    routes:unique.map(({route,preferences})=>({
      label:route.label,plan_type:route.plan_type,
      estimated_total_cost_usd:route.estimated_total_cost_usd??null,cost_basis:route.cost_basis||null,
    estimated_total_tokens:route.estimated_total_tokens??null,
      quality_evidence_status:route.quality_evidence_status??null,
      preferences,
      steps:(route.steps||[]).map(s=>({subtask_id:s.subtask_id,model_id:s.model_id,
        input_tokens_est:s.input_tokens_est??null,output_tokens_est:s.output_tokens_est??null,
        depends_on:s.depends_on||[]}))
    })),
    ranking_basis:preview?.planning_only===true
      ?'三策略不同目标：省钱优先费用；均衡只在完整同尺度分数可比时找质量/成本折中点；质量优先考虑可信评分层级和同协议同维度的局部观测。缺失能力维度不估分，不能宣称最终答案质量已认证。'
      :preview?.quality_priority_differentiated===true
        ?'任务有可核验质量约束；按当前可执行策略评分'
        :'部分任务缺少可比较质量证据，不能声称质量偏好差异',
    differences:unique.length>1
      ?unique.map(({route,preferences})=>({
          label:route.label,
          note:route.plan_type==='direct'?'单步直接完成，无中间结果传递开销':'按依赖拆分，独立子任务可并行，但需要上下文传递与合并'}))
      :['当前没有其他可行路线可供比较；证据不足时不虚构差异。']
  };
}

function conclusion({executed,mode,view,preview,prompt}) {
  const done=['任务结构与依赖已分析','候选模型能力与质量已检查','已生成 Token 预测','已完成模型分配比较'];
  if(executed)done.push(view?.status==='failed'?'执行已提交但返回失败':mode==='course_mock'?'模拟执行已完成':mode==='real_execution'?'真实模型执行':'执行情况已记录（模式尚未核验）');
  const limitations=[];
  if(preview?.materials?.requires_review)limitations.push('材料待复核 / attachment review required: '+(preview.materials.warnings||[]).join(' · '));
  if(preview?.routes?.some(route=>route.quality_evidence_status==='estimated'))limitations.push('规划分包含估计值，不代表最终答案准确率。');
  else if(preview&&preview.quality_evidence_status!=='configured')limitations.push('部分能力维度缺少历史质量证据，质量结果不可保证。');
  limitations.push(preview?.planning_only?'本项目只进行任务规划；费用与 Token 为估算值。':'费用与 Token 为预测值；无完整 Provider 回执时实际用量为 null。');
  if(executed&&mode==='course_mock')limitations.push('此运行使用模拟输出，未生成真实模型答案。');
  limitations.push(...taskCapabilityNotes(prompt).filter(n=>n.includes('不能')));
  return {completed:done,limitations,
    prediction_vs_measured:executed
      ?'预计 Token / 费用为预测；Provider Actual 仅在完整回执核验后展示，未知时为 null。'
      :(preview?.planning_only?'本报告仅含规划预测，未执行任何子任务模型调用。':'本报告仅含预览预测，尚未执行任何模型调用。')};
}

const preferenceName = key => STRATEGIES.find(s=>s.key===key)?.name||key||'未选择';

export function buildAnalysisReport({session,request,preview,selectedPreference='balanced',selectedTopology='auto',selectionMode='strategy',reportId=null,createdAt=null}) {
  preview=materialDisplayCopy(preview);
  const routes=routesSummary(preview);
  const prompt=displayMaterialText(preview?.original_prompt||request.original_prompt||'');
  const display=resolveDisplayRoute(preview,selectedPreference,
    preview?.planning_only&&selectionMode==='structure'?selectedTopology:'auto');
  const strategy=display.route;
  const isManual=preview?.planning_only&&display.source==='manual_structure_preview';
  const displayLabel=isManual?'手动结构预览（'+preferenceName(selectedPreference)+'排序参考）':preferenceName(selectedPreference);
  return {
    id:reportId||makeId('rep'),sessionId:session.id,createdAt:createdAt||new Date().toISOString(),
    type:'analysis_preview',source:'smarttoken_preview',executed:false,
    chat_context:chatContext(session),
    title:(preview?.planning_only?'模型规划 · ':'任务分析 · ')+(String(prompt).trim().replace(/\s+/g,' ').slice(0,60)||session.title||'当前任务'),
    scenario:session.title||'任务分析',task_prompt:prompt,
    materials:materialProvenance(preview?.materials),
    summary:`${String(prompt).slice(0,90)} · 三种偏好共采用 ${routes.length} 条不同物理路线（Direct/Split 的未选中可行备选另行对照），当前选择${displayLabel}；${strategy?`预计费用 ${displayCost(strategy.estimated_total_cost_usd,strategy)}，${strategy.steps?.length??0} 步`: '尚无可行路线'}。${preview?.planning_only?'此为规划结果，不进行模型执行。':'本报告尚未执行。'}`,
    understanding:understanding(preview,prompt),
    task_plan:preview?.task_plan?.request_id===preview?.request_id?preview.task_plan:null,
    planning_diagnostics:preview?.planning_diagnostics??null,
    optimization:optimization(preview),
    conclusion:conclusion({executed:false,mode:null,view:null,preview,prompt}),
    request:{request_id:request.request_id,preview_request_id:request.request_id,status:preview.status,
      data_mode:preview.data_mode,callable_model_count:preview.callable_model_count,
      planning_model_count:preview.planning_model_count??null,planning_only:preview.planning_only===true},
    selection:{preference:selectedPreference,label:displayLabel,
      selection_mode:isManual?'manual_structure_preview':selectionMode,
      structure_choice:isManual?display.topologyChoice:'auto',
      is_strategy_recommendation:!isManual,
      selection_scope:preview?.planning_only?'analysis_preview_only':'run_preference',
      route_identity:routeSignature(strategy),planned_route:strategy?routeSnapshot(strategy):null,
      execution_request_id:null,matched_execution:null},
    routes,
    metrics:{...emptyMetrics},
    methodology:preview?.planning_only?'离线规划：ML 任务拆分与能力分类、模型评估的可追溯历史质量与输入/输出单价、DL 按模型分别预测输出 Token，输入 Token 按模型训练统计估计；Optimization 按依赖、上下文与预算分配模型。不执行任何候选模型，不包含提供商实测用量。':'数据来自正式路线预览。费用与 Token 为预测值；质量为历史代理或未知，不是答案正确率；本报告尚未执行模型调用，不包含提供商实测用量。'
  };
}

/** A separate, immutable-purpose report: contains ONLY the user-selected plan.
 * It is not the comparison report and must never imply that preview executed. */
export function buildFinalPlanReport({session,request,preview,selectedPreference='balanced',
    selectedTopology='auto',selectionMode='strategy',reportId=null,createdAt=null}) {
  const base=buildAnalysisReport({session,request,preview,selectedPreference,
    selectedTopology,selectionMode,reportId,createdAt});
  const route=base.selection?.planned_route;
  if(!route?.steps?.length)throw new Error('当前没有可导出的有效规划路线');
  return {
    ...base,
    report_purpose:'final_plan',
    source:'smarttoken_final_plan',
    title:'最终方案报告 · '+(String(base.task_prompt).trim().replace(/\s+/g,' ').slice(0,60)||session.title||'当前任务'),
    summary:'当前已选 '+(route.plan_type==='split'?'Split':'Direct')+
      ' 方案，采用模型：'+route.steps.map(s=>s.subtask_id+'→'+s.model_id).join('、')+
      '；预计费用 '+displayCost(route.estimated_total_cost_usd,route)+'。仅规划，未执行模型。',
    understanding:{...base.understanding,plan_type:route.plan_type,
      plan_shape:route.plan_type==='split'?'Split · '+route.steps.length+' 步':'Direct · 1 步',
      dag_text:describeDag(route.steps)},
    task_plan:null, // Original ML proposal is NOT the selected plan.
    selection:{...base.selection,label:(base.selection.selection_mode==='manual_structure_preview'?'手动选择':'策略推荐')+' · '+(route.plan_type==='split'?'Split':'Direct')},
    routes:[route], // Never include the unselected topology in the final report.
    optimization:{planning_only:base.optimization.planning_only,
      planning_model_count:base.optimization.planning_model_count,
      prediction_model_count:base.optimization.prediction_model_count,
      routes:[route],topology_comparison_by_preference:{},
      candidate_note:'仅展示当前选定规划。'},
    methodology:'最终规划快照：仅记录用户当前选定的模型、步骤、依赖、预测 Token 和费用。所有值为规划预测，非真实执行或质量保证。'
  };
}

export function buildRunReport({session,request,result,view,preview,selectedPreference='balanced',
  selectedPreview=null,reportId=null,createdAt=null,previewRequestId=null}) {
  const planText=new Map(taskPlanSteps(preview?.task_plan).map(s=>[s.subtask_id,s]));
  const steps=(view?.steps||[]).map(s=>({
    subtask_id:s.subtask_id,model_id:s.model_id,step_kind:s.step_kind,
    instruction:planText.get(s.subtask_id)?.instruction||null,
    dimensions:planText.get(s.subtask_id)?.dimensions||[],
    input_refs:planText.get(s.subtask_id)?.input_refs||[],
    attempt:s.attempt??null,execution_status:s.execution_status,depends_on:s.depends_on,
    input_tokens_est:s.input_tokens_est,output_tokens_est:s.output_tokens_est,
    actual_input_tokens:s.actual_input_tokens,actual_output_tokens:s.actual_output_tokens,
    usage_source:s.usage_source}));
  const mode=view?.mode??'unspecified';
  const isMock=['course_mock','mock'].includes(mode);
  const completed=view?.status==='completed' && result?.status==='completed';
  const prompt=displayMaterialText(preview?.original_prompt||request.original_prompt||'');
  const route=preferenceRoute(selectedPreview||preview,selectedPreference);
  const matched=routeMatchesExecution(route,view);
  return {
    id:reportId||makeId('rep'),sessionId:session.id,createdAt:createdAt||new Date().toISOString(),
    type:'smarttoken_run',source:'smarttoken_run',executed:true,
    title:'运行报告 · '+(session.title||'当前任务'),
    scenario:session.title||'任务执行',task_prompt:prompt,
    summary:`${String(prompt).slice(0,90)} · 选择${preferenceName(selectedPreference)}执行，状态 ${result.status}。预览路线与执行分配${matched===true?'一致':matched===false?'不一致':'尚无法核对'}。${isMock?'本次为模拟执行。':''}`,
    understanding:understanding(preview,prompt),
    task_plan:preview?.task_plan?.request_id===preview?.request_id?preview.task_plan:null,
    planning_diagnostics:preview?.planning_diagnostics??null,
    optimization:optimization(preview),
    conclusion:conclusion({executed:true,mode,view,preview,prompt}),
    request:{request_id:request.request_id,preview_request_id:previewRequestId||preview?.request_id||request.request_id,
      status:result.status,mode,selected_plan:view?.selected_plan??null},
    selection:{preference:selectedPreference,label:preferenceName(selectedPreference),
      route_identity:routeSignature(route),planned_route:route?routeSnapshot(route):null,
      execution_request_id:request.request_id,matched_execution:matched},
    run:{
      request_id:request.request_id,status:result.status,mode,
      selected_plan:view?.selected_plan??null,
      estimated_total_cost_usd:view?.estimated_total_cost_usd??null,
      actual_total_cost_usd:view?.actual_total_cost_usd??null,
      actual_usage_complete:view?.actual_usage_complete===true,
      course_mock_answer:completed&&isMock&&typeof result.final_answer==='string'?result.final_answer:null,
      final_answer_real:completed&&mode==='real_execution'&&typeof result.final_answer==='string'?result.final_answer:null,steps,
      dag_text:describeDag(latestTaskSteps(steps),{phase:'executed'}),
      preview_recompute_note:`正式 /api/v1/run 按已选择的${preferenceName(selectedPreference)}约束重新计算 Top-1；分配与执行前预览${matched===true?'一致':matched===false?'不同，须检查模型目录或服务状态变化':'尚不能核对'}。`,
      selected_preference:selectedPreference,route_matched:matched},
    preview_route_label:preview?.routes?.[0]?.label??null,
    routes:preview?routesSummary(preview):[],
    metrics:{...emptyMetrics},
    methodology:'数据来自执行接口与服务端回执。模拟执行不是实际模型回答；没有可信回执时实际 Token 和费用保留未知。'
  };
}

/** An execution error must remain visible in the task's actual history.
 * Do not invent an ExecutionView or any provider usage on failed requests. */
export function buildFailedRunReport({session,request,preview,error,selectedPreference='balanced',
  reportId=null,createdAt=null,previewRequestId=null}) {
  const original=buildAnalysisReport({session,request,preview,selectedPreference,reportId,createdAt});
  const message=String(error?.message||error||'执行未完成');
  return {...original,type:'smarttoken_run',source:'smarttoken_run',executed:false,
    title:'执行未完成 · '+(session.title||'当前任务'),
    summary:`${displayMaterialText(request.original_prompt).slice(0,85)} · ${preferenceName(selectedPreference)} · 执行未完成：${message}`,
    request:{...original.request,request_id:request.request_id,
      preview_request_id:previewRequestId||preview?.request_id||request.request_id,status:'failed',mode:'unavailable'},
    selection:{...original.selection,execution_request_id:request.request_id,matched_execution:null},
    run:{request_id:request.request_id,status:'failed',mode:'unavailable',error:message,
      selected_plan:null,estimated_total_cost_usd:null,actual_total_cost_usd:null,
      actual_usage_complete:false,steps:[],course_mock_answer:null,final_answer_real:null,
      preview_recompute_note:'执行未完成，不存在可核验的 Provider Usage。'},
    conclusion:{...original.conclusion,completed:['分析路线预览（仅预测）'],
      limitations:[message,'执行未完成，Actual Token 和费用未知。']},
    methodology:'预览来自 /api/v1/routes；执行失败或缺少有效回执，未伪造实际用量与执行答案。'};
}

/** A task always has a journal entry, even if its first preview fails. */
export function buildPendingAnalysisReport({session,request,reportId=null,createdAt=null}) {
  return {
    id:reportId||makeId('rep'),sessionId:session.id,
    createdAt:createdAt||new Date().toISOString(),type:'analysis_preview',
    source:'smarttoken_preview',executed:false,
    chat_context:chatContext(session),
    title:session.title||'新任务',scenario:session.title||'任务',task_prompt:displayMaterialText(request.original_prompt),
    summary:displayMaterialText(request.original_prompt),understanding:{task_summary:displayMaterialText(request.original_prompt),plan_type:null},
    request:{request_id:request.request_id,status:'analyzing'},
    selection:{label:preferenceName(request.constraints.quality_priority)},
    routes:[],metrics:{...emptyMetrics},
    methodology:'仅记录任务提交；尚无 ML/路由结果。'
  };
}
export function buildFailedPreviewReport({session,request,error,reportId=null,createdAt=null}) {
  const record=buildPendingAnalysisReport({session,request,reportId,createdAt});
  const message=String(error?.message||error||'分析失败').slice(0,500);
  return {...record,title:'分析未完成 · '+(session.title||'任务'),
    request:{...record.request,status:'failed'},error:message,
    summary:displayMaterialText(request.original_prompt),methodology:'分析请求未完成，未产生可执行路线或 Token 预测。'};
}
export function buildPendingRunReport({session,request,preview,selectedPreference,
  reportId=null,createdAt=null,previewRequestId=null}) {
  const report=buildAnalysisReport({session,request:{...request,request_id:preview.request_id},preview,
    selectedPreference,reportId,createdAt});
  return {...report,type:'smarttoken_run',source:'smarttoken_run',executed:false,
    title:'正在处理 · '+(session.title||'任务'),
    request:{...report.request,request_id:request.request_id,
      preview_request_id:previewRequestId||preview.request_id,status:'preparing'},
    selection:{...report.selection,execution_request_id:request.request_id},
    run:{request_id:request.request_id,status:'preparing',mode:'pending',
      selected_plan:null,actual_total_cost_usd:null,actual_usage_complete:false,
      steps:[],course_mock_answer:null,final_answer_real:null},
    methodology:'仅记录已开始的执行流程；不代表已调用 Provider。'};
}
