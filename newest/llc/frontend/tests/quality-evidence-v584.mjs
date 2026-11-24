/* V5.8.4: never promote partial independent evidence to certified route quality. */
import assert from 'node:assert/strict';
import {routesPanelHtml,topologyComparisonHtml} from '../js/core/formal-routes.js';
import {candidateEvidenceTableHtml} from '../js/services/candidate-evidence-view.js';
const makeStep=(id,model)=>({subtask_id:id,model_id:model,function:'订单数据与知识分析',
  dimensions:['reasoning','knowledge'],depends_on:[],input_tokens_est:100,output_tokens_est:100,
  base_input_tokens_est:100,context_transfer_tokens_est:0,quality_evidence:[]});
const route=(model,cost)=>({plan_type:'direct',steps:[makeStep('DIRECT',model)],
  estimated_total_cost_usd:cost,planning_only:true,runnable:false,
  planning_status:'provisional',quality_evidence_status:'incomplete',
  ranking_evidence:{quality_metric_basis:'unavailable',quality_metric_value:null,
    partial_same_protocol_observed_dimensions:model.includes('specialist')?1:0,
    partial_total_required_dimensions:2}});
const cheap=route('budget-model',.00005),research=route('research-specialist',.0015);
const comparison=(pref,preferred)=>({preference:pref,selected_plan_type:'direct',
  selection_explanation:'当前策略比较了质量证据与完整预计费用',
  structures:{direct:{plan_type:'direct',status:'feasible',route:preferred,
    is_selected:true,ranking_evidence:preferred.ranking_evidence},
    split:{plan_type:'split',status:'unavailable',route:null,reason:'LY 没有拆分',
      ranking_evidence:null}}});
const preview={routing_view_version:'1.0',request_id:'quality-v584',planning_only:true,
  routes:[cheap,research],planning_model_count:3,
  recommendations:['cost_first','balanced','quality_first'].map(pref=>({preference:pref,
    route:pref==='quality_first'?research:cheap})),
  topology_comparison_by_preference:{cost_first:comparison('cost_first',cheap),
    balanced:comparison('balanced',cheap),quality_first:comparison('quality_first',research)},
  task_plan:{request_id:'quality-v584',direct_task:{...research.steps[0],instruction:'分析'},subtasks:[]}};
const c=topologyComparisonHtml(preview,'quality_first');
assert.match(c,/已观测 1\/2 项任务相关独立分项/);
assert.match(c,/不能据此断言答案质量/);
const h=routesPanelHtml(preview,{selectedPreference:'quality_first'});
assert.match(h,/data-active-preference="quality_first"/);
assert.match(h,/research-specialist/);
assert.match(h,/budget-model/);
assert.equal((h.match(/class="strategy-price"/g)||[]).length,2);
assert.equal((h.match(/class="strategy-shared-route"/g)||[]).length,1);
assert.doesNotMatch(h,/质量已认证通过/);
const evidenceHtml=candidateEvidenceTableHtml([{
  model_id:'research-specialist',planning_status:'provisional',rank:1,
  is_selected:true,estimated_cost_usd:.0015,all_task_dimensions:['reasoning','knowledge'],
  independent_benchmark_scores:{reasoning:95},independent_observed_count:1,
  independent_benchmark_complete:false,known_comparable_historical_scores:{},
  official_raw_evidence_by_dimension:{},missing_quality_dimensions:['knowledge']
}],{selectedModelId:'research-specialist',preference:'quality_first',budgetVerified:true});
assert.match(evidenceHtml,/仅部分任务相关维度有同版独立观测/);
assert.match(evidenceHtml,/未测能力仍未知/);
assert.match(evidenceHtml,/备选已按全路线预算核算/);
console.log('V5.8.4: partial quality evidence labeling and honest 3-strategy display PASS');
