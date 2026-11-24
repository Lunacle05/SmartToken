import assert from 'node:assert/strict';
import {routesPanelHtml} from '../js/core/formal-routes.js';
import {candidateEvidenceTableHtml,topThreeCandidateRows} from '../js/services/candidate-evidence-view.js';
import {buildAnalysisReport} from '../js/services/smarttoken-report.js';
import {selectedCandidateEvidence} from '../js/services/evidence-summary.js';
import {reportToMarkdown} from '../js/services/markdown-export.js';

const names=['claude-opus-5-5','claude-sonnet-5-5','claude-haiku-5-5',
  'claude-haiku-4-5-20251001','claude-sonnet-4-5-20250929',
  'deepseek-flash','deepseek-v4-pro'];
const rows=names.map((model_id,i)=>({
  model_id,planning_status:'provisional',estimated_cost_usd:(i+1)*.001,
  all_task_dimensions:['math','reasoning'],missing_quality_dimensions:['math'],
  known_comparable_historical_scores:{},
  independent_benchmark_scores:i<3?{math:97-i,reasoning:91-i}:{},
  independent_benchmark_complete:i<3,
  independent_benchmark_mean:i<3?94-i:null,
  independent_benchmark_protocol:'LiveBench-v1-2026-06-25-category-mean',
  independent_evaluated_label:'research-setting',independent_benchmark_source_url:'https://livebench.ai/v1/',
  official_raw_evidence_by_dimension:{math:{status:'not_published_for_exact_version',benchmarks:[]},
    reasoning:{status:'not_published_for_exact_version',benchmarks:[]}}
}));
const steps=['T1','T2','T3','T4'].map((id,i)=>({
  subtask_id:id,model_id:i%2?'deepseek-flash':'claude-opus-5-5',
  function:['整理数据','计算增长率','分析反馈','汇总报告'][i],
  dimensions:['math','reasoning'],depends_on:i===0?[]:['T1'],input_refs:['original_prompt'],
  input_tokens_est:80,output_tokens_est:100,quality_evidence:[]
}));
const route={plan_type:'split',label:'质量方案',steps,
  estimated_total_cost_usd:.023,quality_evidence_status:'incomplete',
  planning_status:'provisional',planning_only:true,runnable:false,
  cost_basis:'yjr_historical_per_token_proxy'};
const top3={};
for(const step of steps){
  top3[step.subtask_id]=[
    {...rows.find(r=>r.model_id===step.model_id),rank:1,is_selected:true},
    {...rows[2],rank:2,is_selected:false},
    {...rows[6],rank:3,is_selected:false}
  ].filter((r,i,a)=>a.findIndex(q=>q.model_id===r.model_id)===i);
}
const plan={request_id:'test-v57',direct_task:{subtask_id:'DIRECT',instruction:'分析',dimensions:['math'],depends_on:[],input_refs:['original_prompt'],output_type:'text'},
  subtasks:steps.map(s=>({...s,instruction:s.function,output_type:'text'}))};
const preview={routing_view_version:'1.0',request_id:'test-v57',status:'ready',planning_only:true,
  planning_model_count:7,callable_model_count:0,quality_priority:'balanced',
  candidate_model_evidence_by_plan_type:{split:Object.fromEntries(steps.map(s=>[s.subtask_id,rows]))},
  candidate_top3_by_preference:{balanced:{plan_type:'split',
    candidate_count_per_task:Object.fromEntries(steps.map(s=>[s.subtask_id,7])),candidates_by_task:top3}},
  routes:[route],recommendations:['cost_first','balanced','quality_first'].map(preference=>({preference,route})),task_plan:plan};
const html=routesPanelHtml(preview,{selectedPreference:'balanced'});
// Module order is a UI contract; headings may change without breaking the workflow.
const sections=['strategies','topology','dag','top3'];
const positions=sections.map(name=>html.indexOf(`data-route-section="${name}"`));
assert(positions.every(n=>n>=0),'planning modules must all render, including legacy topology fallback');
assert(positions.every((n,i)=>i===0||n>positions[i-1]),'planning modules must remain in order');
assert.match(html,/这条旧规划没有保存两种结构的独立结果/);
assert.match(html,/不能从历史卡片推断 Split/); 
assert.match(html,/采用模型/);
assert.match(html,/data-selected-top3="balanced"/);
assert.match(html,/Top 3/);
assert.equal((html.match(/<tr class="capability-selected">/g)||[]).length,4);
assert.equal((html.match(/<tr class=""/g)||[]).length,8);
assert.equal((html.match(/备选 1/g)||[]).length,4);
assert.doesNotMatch(html,/not_published_for_exact_version|benchmark_points|<th>状态与缺口/);
// A verified observation only travels as an independent benchmark, not a historical quality guarantee.
assert.match(html,/LiveBench 同版分项/);
assert.match(html,/质量门槛仍待验证/);
const report=buildAnalysisReport({session:{id:'s',title:'四步订单报告'},
  request:{request_id:'test-v57',original_prompt:'生成分析报告'},preview,selectedPreference:'balanced'});
const evidence=selectedCandidateEvidence(report);
assert.equal(evidence.length,12);
for(const taskId of ['T1','T2','T3','T4']){
  const entries=evidence.filter(r=>r.subtaskId===taskId);
  assert.equal(entries.length,3);
  assert.equal(entries[0].model_id,steps.find(s=>s.subtask_id===taskId).model_id);
  assert.equal(entries[0].is_selected,true);
}
const md=reportToMarkdown(report);
assert(md.indexOf('## 二、选中的总路线')<md.indexOf('## 三、各 Task 前三名'));
assert(md.indexOf('## 三、各 Task 前三名') < md.indexOf('### Direct / Split 两种结构的独立比较'));
assert.match(md,/^## [一二三四五六七八九十]+、[^\n]*路线[^\n]*(比较|对比)[^\n]*$/m);
assert.match(md,/\| 路线 \| 结构 \| 采用模型 \|/);
assert.match(md,/https:\/\/livebench.ai\/v1\//);
assert.equal(md.split('\n').filter(line=>/^\| T[1-4] \|/.test(line)).length,16); // 4 assignment + 12 candidate rows
const visible=topThreeCandidateRows(rows,{selectedModelId:'deepseek-flash'});
assert.equal(visible.length,3);
assert.equal(visible[0].model_id,'deepseek-flash');
assert.equal((candidateEvidenceTableHtml(rows,{selectedModelId:'deepseek-flash'}).match(/<tr class=/g)||[]).length,3);
console.log('V5.7 route overview, per-task selected-first Top3, evidence and MD export PASS');
