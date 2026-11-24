/* V5.8.3: genuine topology-first preview, honest same-route display, long DAG node. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {routesPanelHtml} from '../js/core/formal-routes.js';
import {resolveDisplayRoute} from '../js/core/route-choice.js';
import {buildDag,dagHtml} from '../js/core/dag.js';
import {buildAnalysisReport} from '../js/services/smarttoken-report.js';

const id='v583-preview';
const longTitle='先整理订单数据，计算各类商品的增长率，再分析用户反馈，最后综合每一步的结构化结果生成具有清晰来源的报告，不能只留下半句被截断的说明';
const row=(subtask_id,model_id,depends_on=[],input=30,output=40)=>({subtask_id,model_id,
  function:longTitle,depends_on,dimensions:['reasoning'],
  input_tokens_est:input,output_tokens_est:output,base_input_tokens_est:input,
  context_transfer_tokens_est:0,estimated_step_cost_usd:0.001});
const direct={plan_type:'direct',label:'省钱方案',steps:[row('DIRECT','deepseek-flash',[],61,1686)],
  estimated_total_cost_usd:0.0020415,planning_status:'provisional',quality_evidence_status:'incomplete'};
const split={plan_type:'split',label:'研究性分工',steps:[
  row('T1','claude-haiku-5-5',[],80,110),row('T2','deepseek-flash',['T1'],190,140),
  row('T3','deepseek-flash',['T1'],210,160),row('T4','claude-haiku-5-5',['T2','T3'],410,220)],
  estimated_total_cost_usd:0.0069509,planning_status:'provisional',quality_evidence_status:'incomplete'};
const strategy=['cost_first','balanced','quality_first'];
const candidate=(step,rank=1)=>({model_id:step.model_id,rank,planning_status:'provisional',
  estimated_cost_usd:0.001,required_dimensions:['reasoning'],official_raw_evidence_by_dimension:{},
  known_comparable_historical_scores:{}});
const shortlist=route=>({plan_type:route.plan_type,budget_verified:true,
  candidates_by_task:Object.fromEntries(route.steps.map(s=>[s.subtask_id,[candidate(s)]])),
  candidate_count_per_task:Object.fromEntries(route.steps.map(s=>[s.subtask_id,7]))});
const option=(kind,route)=>({plan_type:kind,status:'feasible',is_selected:kind==='direct',
  route,total_task_count:route.steps.length,verified_quality_task_count:0,
  same_protocol_complete_task_count:0,
  ranking_evidence:{quality_metric_value:null,quality_metric_basis:'unavailable'}});
const cmp=Object.fromEntries(strategy.map(p=>[p,{
  selected_plan_type:'direct',selection_explanation:'当前无完整质量证据，由成本决胜',
  topology_quality_caveat:'任务不同，不能直接推论答案质量',
  structures:{direct:option('direct',direct),split:option('split',split)}
}]));
const preview={routing_view_version:'1.0',request_id:id,planning_only:true,
  planning_model_count:7,routes:[direct],
  recommendations:strategy.map(preference=>({preference,route:direct})),
  topology_comparison_by_preference:cmp,
  candidate_top3_by_preference_and_topology:Object.fromEntries(strategy.map(pref=>[pref,
    {direct:shortlist(direct),split:shortlist(split)}])),
  task_plan:{request_id:id,direct_task:{...direct.steps[0],instruction:longTitle},
    subtasks:split.steps.map(s=>({...s,instruction:longTitle}))}};

const recommended=routesPanelHtml(preview,{selectedPreference:'balanced',selectedTopology:'auto',selectionMode:'strategy'});
const switched=routesPanelHtml(preview,{selectedPreference:'balanced',selectedTopology:'split',selectionMode:'structure'});
assert.match(recommended,/data-active-plan="direct"/);
assert.match(switched,/data-active-plan="split"/);
assert.match(switched,/data-active-topology="split"/);
assert.match(switched,/data-dag-plan="split"/);
assert.match(switched,/data-select-topology="direct"/);
assert.match(switched,/data-select-topology="split"/);
assert.match(switched,/手动预览/);
assert.match(switched,/T1 · 查看前 3 名模型/);
assert.match(switched,/T4 · 查看前 3 名模型/);
assert.doesNotMatch(switched.slice(switched.indexOf('data-selected-dag="balanced"'),switched.indexOf('data-selected-top3="balanced"')), /data-node="DIRECT"/);
assert.match(switched.slice(switched.indexOf('data-selected-dag="balanced"'),switched.indexOf('data-selected-top3="balanced"')), /data-from="T2" data-to="T4"/);
assert.equal(resolveDisplayRoute(preview,'balanced','split').route.steps.length,4);
assert.equal(resolveDisplayRoute(preview,'balanced','direct').route.steps.length,1);
assert.equal((recommended.match(/class="strategy-shared-route"/g)||[]).length,2);
assert.equal((recommended.match(/class="strategy-price"/g)||[]).length,1,'do not reproduce three identical pricing cards');
assert.equal((recommended.match(/data-select-preference="/g)||[]).length,3,'every strategy is still selectable');
assert.doesNotMatch(switched,/完整模型池当作预算内前三名/);

const unavailable=structuredClone(preview);
unavailable.topology_comparison_by_preference.balanced.structures.split={status:'infeasible',reason:'本结构超预算',route:null};
assert.equal(resolveDisplayRoute(unavailable,'balanced','split').route.plan_type,'direct','never invent an unavailable split');
assert.match(routesPanelHtml(unavailable,{selectedPreference:'balanced'}),/本结构超预算/);
assert.doesNotMatch(routesPanelHtml(unavailable,{selectedPreference:'balanced'}),/data-select-topology="split"/);

const session={id:'sid',title:'订单',messages:[]};
const request={request_id:id,original_prompt:'订单分析',constraints:{quality_priority:'balanced'}};
const report=buildAnalysisReport({session,request,preview,selectedPreference:'balanced',
  selectedTopology:'split',selectionMode:'structure',reportId:'report-id'});
assert.equal(report.selection.selection_mode,'manual_structure_preview');
assert.equal(report.selection.structure_choice,'split');
assert.equal(report.selection.planned_route.steps.length,4);
assert.equal(report.selection.is_strategy_recommendation,false);
assert.equal(report.executed,false);
assert.equal(report.optimization.candidate_top3_by_preference_and_topology.balanced.split.plan_type,'split');
const graph=dagHtml(buildDag(direct.steps));
assert.match(graph,/dag-graph-single/);
assert.match(graph,/具有清晰来源/,'long task title fully present in node title/matrix');
assert.doesNotMatch(graph,/留下半句被截断的说明…/);
assert.match(graph,/data-node="DIRECT"/);
const page=readFileSync(new URL('../js/pages/chat-page.js',import.meta.url),'utf8');
assert.match(page,/data-select-topology/);
assert.doesNotMatch(page,/id="chat-priority"/);
assert.match(page,/selectedTopology:structure/);
console.log('V5.8.3: structure-first route, DAG, verified Top 3, report and layout PASS');
