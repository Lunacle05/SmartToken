import assert from 'node:assert/strict';
import {routesPanelHtml,topologyComparisonHtml} from '../js/core/formal-routes.js';
import {buildAnalysisReport} from '../js/services/smarttoken-report.js';
import {reportToMarkdown} from '../js/services/markdown-export.js';

const st=id=>({subtask_id:id,model_id:'deepseek-flash',function:'订单统计',
  dimensions:['reasoning'],input_tokens_est:55,output_tokens_est:80,depends_on:[],quality_evidence:[]});
const direct={plan_type:'direct',label:'省钱方案',steps:[st('DIRECT')],
  estimated_total_cost_usd:.002,quality_evidence_status:'incomplete',planning_only:true,
  cost_basis:'yjr_historical_per_token_proxy'};
const split={plan_type:'split',label:'质量方案',steps:[st('T1'),st('T2'),st('T3'),st('T4')],
  estimated_total_cost_usd:.004,quality_evidence_status:'incomplete',planning_only:true,
  cost_basis:'yjr_historical_per_token_proxy'};
const comparison={selected_plan_type:'direct',preference:'balanced',
  selection_explanation:'两种结构都可行；按当前策略，主要差异来自「完整预计费用」。',
  topology_quality_caveat:'不同的任务集合不能直接作为最终质量比较。',
  structures:{
    direct:{plan_type:'direct',status:'feasible',is_selected:true,route:direct,
      total_task_count:1,verified_quality_task_count:0,same_protocol_complete_task_count:0},
    split:{plan_type:'split',status:'feasible',is_selected:false,route:split,
      total_task_count:4,verified_quality_task_count:0,same_protocol_complete_task_count:0}
  }};
const preview={routing_view_version:'1.0',planning_only:true,request_id:'id',routes:[direct],
  status:'ready',recommendations:['cost_first','balanced','quality_first'].map(preference=>({preference,route:direct})),
  topology_comparison_by_preference:{balanced:comparison},task_plan:{request_id:'id',direct_task:{...st('DIRECT'),instruction:'订单统计'},
    subtasks:split.steps.map(s=>({...s,instruction:s.function}))},
  candidate_model_evidence_by_plan_type:{direct:{DIRECT:[]}},
  candidate_top3_by_preference:{balanced:{plan_type:'direct',candidates_by_task:{}}}};
const rendered=routesPanelHtml(preview,{selectedPreference:'balanced'});
const order=['strategies','topology','dag','top3'].map(name=>rendered.indexOf(`data-route-section="${name}"`));
assert(order.every(n=>n>=0),'all four planning modules should render');
assert(order.every((n,i)=>i===0||n>order[i-1]),'planning modules must follow selected route');
assert.match(rendered,/T1 · deepseek-flash/);
assert.match(rendered,/可行备选/);
assert.match(rendered,/③ 当前查看的 DAG/);
assert.doesNotMatch(rendered,/PLAN_BASELINE_MODEL_MISMATCH/);
const other=topologyComparisonHtml({topology_comparison_by_preference:{balanced:{...comparison,
  structures:{...comparison.structures,split:{status:'unavailable',reason:'未开启拆分',route:null}}}}},'balanced');
assert.match(other,/未开启拆分/);
const report=buildAnalysisReport({session:{id:'s',title:'订单'},request:{request_id:'id',original_prompt:'分析'},preview,selectedPreference:'balanced'});
assert(report.optimization.topology_comparison_by_preference.balanced.structures.split.route);
const md=reportToMarkdown(report);
assert(md.indexOf('## 二、选中的总路线')<md.indexOf('## 三、各 Task 前三名'));
assert.match(md,/Direct \/ Split 两种结构的独立比较/);
assert.match(md,/可行备选/);
console.log('V5.8.1: separate Direct/Split feasibility and objective evidence PASS');
