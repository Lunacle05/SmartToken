import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {routesPanelHtml} from '../js/core/formal-routes.js';
import {buildAnalysisReport} from '../js/services/smarttoken-report.js';

const steps=[{subtask_id:'T1',model_id:'deepseek-v4-pro',provider:'deepseek',function:'计算并解释',
  dimensions:['reasoning'],depends_on:[],input_refs:['original_prompt'],
  input_tokens_est:120,output_tokens_est:230,quality_evidence:[],planning_quality_status:'qualified'},
  {subtask_id:'T2',model_id:'claude-opus-5-5',provider:'anthropic',function:'综合报告',
  dimensions:['knowledge'],depends_on:['T1'],input_refs:['T1.output'],
  input_tokens_est:530,output_tokens_est:240,quality_evidence:[],planning_quality_status:'provisional'}];
const route={plan_type:'split',label:'质量方案',steps,estimated_total_cost_usd:.0123,
  cost_basis:'yjr_historical_per_token_proxy',quality_evidence_status:'incomplete',
  planning_status:'provisional',planning_only:true,runnable:false};
const preview={routing_view_version:'1.0',request_id:'plan-test',planning_only:true,
  planning_model_count:7,callable_model_count:0,status:'ready',routes:[route],
  recommendations:['cost_first','balanced','quality_first'].map(preference=>({preference,route})),
  task_plan:{request_id:'plan-test',direct_task:{subtask_id:'DIRECT',instruction:'分析',dimensions:[],depends_on:[],input_refs:['original_prompt'],output_type:'text'},
    subtasks:steps.map(s=>({subtask_id:s.subtask_id,instruction:s.function,dimensions:s.dimensions,
       depends_on:s.depends_on,input_refs:s.input_refs,output_type:'text'}))}};
const html=routesPanelHtml(preview,{selectedPreference:'quality_first'});
assert.match(html,/7 个规划候选模型/);
assert.match(html,/当前查看的 DAG · 模型与 Token/);
assert.match(html,/质量待核验/);
assert.match(html,/deepseek-v4-pro/);
assert.match(html,/claude-opus-5-5/);
assert.doesNotMatch(html,/YJR · 按任务能力筛选模型/); // no duplicate reference-only pane
assert.doesNotMatch(html,/执行模型/);
const request={request_id:'plan-test',original_prompt:'分析',constraints:{quality_priority:'quality_first'}};
const report=buildAnalysisReport({session:{id:'session-1',title:'规划任务'},request,preview,
  selectedPreference:'quality_first',reportId:'rep-planning',createdAt:'2026-11-23T05:00:00Z'});
assert.match(report.title,/模型规划/);
assert.equal(report.executed,false);
assert.equal(report.selection.planned_route.steps[0].model_id,'deepseek-v4-pro');
assert.match(report.methodology,/不执行任何候选模型/);
const chat=readFileSync(new URL('../js/pages/chat-page.js',import.meta.url),'utf8');
assert.match(chat,/data\.preview\.planning_only===true/);
assert.match(chat,/查看规划报告/);
console.log('Planning-only UI, selection and nonexecuting report PASS');
