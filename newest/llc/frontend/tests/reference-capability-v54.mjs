import assert from 'node:assert/strict';
import {referenceQuotesHtml} from '../js/core/reference-quotes.js';
const row={plan_type:'split',steps:[
  {subtask_id:'T1',model_id:'qwen3-8b',input_tokens_est:1000,output_tokens_est:2000,dimensions:['coding']},
  {subtask_id:'T2',model_id:'qwen3-8b',input_tokens_est:3000,output_tokens_est:4000,dimensions:['reasoning']} ]};
const scenario={executable_route_signature:'split|T1:qwen3-8b,T2:qwen3-8b',
  quality_source_integrity:'unverified',
  task_quality_assessments:[
    {subtask_id:'T1',dimensions:['coding'],qualified_count:0,provisional_shortlist:[
      {model_id:'deepseek-v4-pro',scored_dimensions:['coding'],missing_dimensions:[]}], candidates:[
        {model_id:'deepseek-v4-pro',status:'pending',reason:'QUALITY_SNAPSHOT_HASH_MISMATCH',
          recorded_quality_scores:{coding:46.2},missing_dimensions:[]}]},
    {subtask_id:'T2',dimensions:['reasoning'],qualified_count:0,provisional_shortlist:[],candidates:[]}],
  cheapest_unverified_allocation:{steps:[{model_id:'deepseek-flash',subtask_id:'T1'}],total_est_usd:.0084},
  single_model_quotes:[{model_id:'deepseek-flash',price_date:'2026-11-05',
    quality_status:'pending',input_usd_per_1m:.3,output_usd_per_1m:1.2,
    total_est_usd:.0084,steps:[{subtask_id:'T1',cost_est_usd:.0027},{subtask_id:'T2',cost_est_usd:.0057}]}]};
const html=referenceQuotesHtml({reference_quote_comparison:[scenario]},row);
assert.match(html,/按任务能力筛选模型/);
assert.match(html,/当前质量评分来源尚未通过一致性校验/);
assert.match(html,/T1/);
assert.match(html,/deepseek-v4-pro/);
assert.match(html,/deepseek-flash/);
assert.match(html,/质量待核验/);
assert.doesNotMatch(html,/按单步最低价格组合/);
assert.doesNotMatch(html,/选择方案/);
console.log('V5.4 quality-aware reference evidence UI PASS');
