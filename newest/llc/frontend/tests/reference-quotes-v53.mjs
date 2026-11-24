import assert from 'node:assert/strict';
import {referenceQuotesHtml} from '../js/core/reference-quotes.js';
import {routesPanelHtml} from '../js/core/formal-routes.js';
const row={plan_type:'split',steps:[
 {subtask_id:'T1',model_id:'qwen3-8b',input_tokens_est:1000,output_tokens_est:2000,depends_on:[],input_refs:['original_prompt'],dimensions:[]},
 {subtask_id:'T2',model_id:'qwen3-8b',input_tokens_est:3000,output_tokens_est:4000,depends_on:['T1'],input_refs:['T1.output'],dimensions:[]}],
 cost_basis:'local_compute_unpriced',estimated_total_cost_usd:0};
const scenario={executable_route_signature:'split|T1:qwen3-8b,T2:qwen3-8b',
 single_model_quotes:[{model_id:'deepseek-flash',provider:'deepseek',price_date:'2026-11-05',
  input_usd_per_1m:.3,output_usd_per_1m:1.2,total_est_usd:.0084,
  steps:[{subtask_id:'T1',cost_est_usd:.0027},{subtask_id:'T2',cost_est_usd:.0057}]}],
 cheapest_unverified_allocation:{total_est_usd:.0084,
  steps:[{subtask_id:'T1',model_id:'deepseek-flash'},{subtask_id:'T2',model_id:'deepseek-flash'}]}};
const p={routing_view_version:'1.0',routes:[row],callable_model_count:1,
 recommendations:['cost_first','balanced','quality_first'].map(preference=>({preference,route:row})),
 reference_quote_comparison:[scenario]};
const html=referenceQuotesHtml(p,row);
assert.match(html,/deepseek-flash/);assert.match(html,/\$0\.00840000/);
assert.match(html,/\$0\.00270000/);assert.match(html,/\$0\.00570000/);
assert.match(html,/不可执行/);assert.match(html,/不是对这些模型逐一预测/);
assert.doesNotMatch(html,/data-select-preference="deepseek/);
assert.equal(referenceQuotesHtml(p,{...row,steps:[{...row.steps[0],model_id:'other'}]}),'');
const panel=routesPanelHtml(p,{selectedPreference:'balanced'});
assert.match(panel,/YJR · 按任务能力筛选模型/);
assert.match(panel,/所选方案 DAG/);
console.log('YJR history-based per-task quote UI; non-executable separation PASS');
