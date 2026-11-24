import assert from 'node:assert/strict';
import {routesPanelHtml,topologyComparisonHtml} from '../js/core/formal-routes.js';

const step=(id,model,base,output,depends_on=[],transfer=0)=>({
  subtask_id:id,model_id:model,function:`${id} 的实际计划任务`,dimensions:['reasoning'],
  depends_on,input_tokens_est:base+transfer,base_input_tokens_est:base,
  context_transfer_tokens_est:transfer,output_tokens_est:output,
  estimated_step_cost_usd:id==='DIRECT'?.002:.003,
  quality_evidence:[]
});
const direct={plan_type:'direct',label:'省钱方案',steps:[step('DIRECT','deepseek-flash',61,1686)],
  estimated_total_cost_usd:.00204150,total_input_tokens_est:61,total_output_tokens_est:1686,
  total_context_transfer_tokens_est:0,planning_only:true,planning_status:'provisional',quality_evidence_status:'incomplete',
  cost_basis:'yjr_historical_per_token_proxy'};
const split={plan_type:'split',label:'质量方案',steps:[
  step('T1','claude-haiku-5-5',80,120),step('T2','deepseek-flash',100,150,['T1'],120),
  step('T3','deepseek-flash',100,200,['T1'],120),step('T4','claude-haiku-5-5',80,150,['T2','T3'],350)],
  estimated_total_cost_usd:.00695090,total_input_tokens_est:850,total_output_tokens_est:620,
  total_context_transfer_tokens_est:590,planning_only:true,planning_status:'provisional',quality_evidence_status:'incomplete',
  cost_basis:'yjr_historical_per_token_proxy'};
const comparison=(pref,selected)=>({
  preference:pref,selected_plan_type:selected,selection_explanation:`当前策略 ${pref} 比较了成本与质量证据`,
  topology_quality_caveat:'两种结构分项任务不相同，不能证明最终答案质量差异。',
  structures:Object.fromEntries(['direct','split'].map(k=>[k,{
    plan_type:k,status:'feasible',is_selected:k===selected,route:k==='direct'?direct:split,
    total_task_count:k==='direct'?1:4,verified_quality_task_count:0,same_protocol_complete_task_count:0,
    ranking_evidence:{quality_metric_basis:'unavailable',quality_metric_value:null}
  }]))
});
const preferences=['cost_first','balanced','quality_first'];
const preview={routing_view_version:'1.0',planning_only:true,request_id:'run-v582',
  planning_model_count:7,route_count:2,routes:[direct,split],
  recommendations:preferences.map(preference=>({preference,route:preference==='quality_first'?split:direct})),
  topology_comparison_by_preference:{cost_first:comparison('cost_first','direct'),
    balanced:comparison('balanced','direct'),quality_first:comparison('quality_first','split')},
  task_plan:{request_id:'run-v582',direct_task:direct.steps[0],subtasks:split.steps.map(s=>({...s,instruction:s.function}))},
  candidate_model_evidence_by_plan_type:{direct:{DIRECT:[]},split:{T1:[],T2:[],T3:[],T4:[]}},
  candidate_top3_by_preference:Object.fromEntries(preferences.map(preference=>[preference,{
    plan_type:preference==='quality_first'?'split':'direct',candidates_by_task:{}}]))};

for(const pref of preferences){
  const html=routesPanelHtml(preview,{selectedPreference:pref});
  assert.match(html,new RegExp(`data-active-preference="${pref}"`));
  const order=['strategies','topology','dag','top3'];
  const indices=order.map(value=>html.indexOf(`data-route-section="${value}"`));
  assert(indices.every(v=>v>=0),`missing module in ${pref}: ${indices}`);
  assert(indices.every((v,i)=>i===0||v>indices[i-1]),`bad module order in ${pref}`);
  assert.match(html,/<th>输入 Token<\/th>/);
  assert.match(html,/<th>输出<\/th>/);
  assert.match(html,/基础 100 \+ 上游 120/);
  assert.doesNotMatch(html,/为什么存在 Split/);
  assert.doesNotMatch(html,/LLC 单一基线模型代理预测/);
  assert.doesNotMatch(html,/附：LY 原始Split 拆分/);
  assert.match(html,/② Direct 与 Split 方案对比/);
  assert.match(html,new RegExp(`data-comparison-preference="${pref}"`));
  assert.match(html,/<div class="topology-comparison-grid">/);
  assert.match(html,/T4 · claude-haiku-5-5/);
  if(pref==='quality_first'){
    assert.match(html,/data-active-plan="split"/);
    assert.match(html,/data-selected-dag="quality_first"/);
    assert.match(html,/data-selected-top3="quality_first"/);
    const selectedDag=html.slice(html.indexOf('data-selected-dag="quality_first"'),html.indexOf('data-selected-top3="quality_first"'));
    assert.match(selectedDag,/data-node="T1"/);assert.match(selectedDag,/data-node="T4"/);
    assert.match(selectedDag,/data-from="T2" data-to="T4"/);
    assert.doesNotMatch(selectedDag,/data-node="DIRECT"/);
  }else{
    assert.match(html,/data-active-plan="direct"/);
    const selectedDag=html.slice(html.indexOf(`data-selected-dag="${pref}"`),html.indexOf(`data-selected-top3="${pref}"`));
    assert.match(selectedDag,/data-node="DIRECT"/);
    assert.doesNotMatch(selectedDag,/data-node="T4"/);
  }
}

const alternate=topologyComparisonHtml({topology_comparison_by_preference:{balanced:{...comparison('balanced','direct'),
  structures:{direct:comparison('balanced','direct').structures.direct,
    split:{status:'infeasible',reason_code:'BUDGET_EXCEEDED',reason:'最便宜的完整 Split 超预算',route:null}}}},
    task_plan:preview.task_plan},'balanced');
assert.match(alternate,/最便宜的完整 Split 超预算/);
assert.match(alternate,/BUDGET_EXCEEDED/);
console.log('V5.8.2: preference-linked Direct/Split, Token, DAG and candidate sections PASS');
