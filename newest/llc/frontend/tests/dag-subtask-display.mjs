/* Regression: actual dependency arrows, every step model/token, no SYH Demo nav. */
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {buildDag,dagHtml,dagText,taskPlanSteps,latestTaskSteps} from '../js/core/dag.js';
import {routesPanelHtml} from '../js/core/formal-routes.js';
import {routeMatchesExecution} from '../js/core/route-choice.js';
import {buildAnalysisReport,buildRunReport} from '../js/services/smarttoken-report.js';
const get=path=>readFile(new URL(path,import.meta.url),'utf8');
const nodes=[
 {subtask_id:'T1',instruction:'整理订单信息',depends_on:[],input_refs:['original_prompt'],dimensions:['knowledge']},
 {subtask_id:'T2',instruction:'计算各品类增长率',depends_on:['T1'],input_refs:['T1.output'],dimensions:['math']},
 {subtask_id:'T3',instruction:'分析用户反馈',depends_on:['T1'],input_refs:['T1.output'],dimensions:['reasoning']},
 {subtask_id:'T4',instruction:'生成报告 <script>bad</script>',depends_on:['T2','T3'],input_refs:['T2.output','T3.output'],dimensions:['knowledge']}
];
const dag=buildDag(nodes);
assert.deepEqual(dag.layers.map(layer=>layer.map(x=>x.subtask_id)),[['T1'],['T2','T3'],['T4']]);
assert.deepEqual(dag.edges,[{from:'T1',to:'T2'},{from:'T1',to:'T3'},{from:'T2',to:'T4'},{from:'T3',to:'T4'}]);
const html=dagHtml(dag);
assert.equal((html.match(/class="dag-graph-edge"/g)||[]).length,4);
for(const [from,to] of [['T1','T2'],['T1','T3'],['T2','T4'],['T3','T4']])
 assert.match(html,new RegExp(`data-from="${from}" data-to="${to}"`));
assert.deepEqual(nodes[1].input_refs,['T1.output']); // data refs retained even if hidden from compact UI
assert.match(html,/待分配/);
assert.match(html,/Token 尚待预测/);
assert.doesNotMatch(html,/<script>/);
assert.match(html,/&lt;script&gt;/);
assert.match(dagText(dag),/T1 → T2/);
assert.equal(taskPlanSteps({subtasks:nodes}).length,4);
const enriched=nodes.map((n,i)=>({...n,function:n.instruction,model_id:i%2?'provider-b':'provider-a',
 input_tokens_est:30+i*10,output_tokens_est:50+i*12}));
const assigned=dagHtml(buildDag(enriched));
assert.match(assigned,/provider-a/);assert.match(assigned,/provider-b/);
assert.match(assigned,/预测输入 \/ 输出/);assert.match(assigned,/30 \/ 50/);
const planned={schema_version:'1.0',request_id:'web-dag-1',subtasks:nodes,direct_task:{
 subtask_id:'DIRECT',instruction:'完成任务',dimensions:[],depends_on:[],input_refs:['original_prompt'],output_type:'text'}};
const route={plan_type:'split',label:'Split',steps:enriched,estimated_total_cost_usd:.0001,
 quality_evidence_status:'incomplete',estimated_quality:null};
const preview={routing_view_version:'1.0',request_id:'web-dag-1',task_plan:planned,routes:[route],
 callable_model_count:2,quality_priority_differentiated:false,
 recommendations:['cost_first','balanced','quality_first'].map(preference=>({preference,routes:[route]}))};
const panel=routesPanelHtml(preview,{selectedPreference:'quality_first'});
assert.match(panel,/任务 DAG/);
assert.match(panel,/所选方案 DAG/);
assert.equal((panel.match(/data-strategy=/g)||[]).length,3);
assert.equal((panel.match(/class="strategy-mini-step"/g)||[]).length,12);
assert.equal((panel.match(/data-step="T4"/g)||[]).length>=1,true);
assert.match(panel,/T3/);assert.match(panel,/T2、T3/);
const directPreview={...preview,task_plan:{...planned,subtasks:[]},routes:[{
 ...route,plan_type:'direct',steps:[{...planned.direct_task,model_id:'provider-a',input_tokens_est:12,output_tokens_est:19}]}],
 recommendations:[]};
assert.match(routesPanelHtml(directPreview),/没有依赖边/);
assert.match(routesPanelHtml({...preview,task_plan:null}),/data-route-section="dag"/);
assert.doesNotMatch(routesPanelHtml({...preview,task_plan:null}),/任务拆分尚未返回/);
const sess={id:'session-1',title:'带 DAG 的任务',messages:[]};
const req={request_id:'web-dag-1',original_prompt:'整理和分析订单并出报告'};
const report=buildAnalysisReport({session:sess,request:req,preview});
assert.equal(report.task_plan.subtasks.length,4);
assert.match(report.understanding.dag_text,/T2 → T4/);
const attempts=[{...enriched[0],step_kind:'task',model_id:'provider-a',attempt:1,
 execution_status:'failed',actual_input_tokens:null,actual_output_tokens:null,usage_source:'mock'},
 {...enriched[0],step_kind:'task',model_id:'provider-b',attempt:2,execution_status:'succeeded',
 actual_input_tokens:null,actual_output_tokens:null,usage_source:'mock'},
 ...enriched.slice(1).map(n=>({...n,step_kind:'task',attempt:1,execution_status:'succeeded',
 actual_input_tokens:null,actual_output_tokens:null,usage_source:'mock'}))];
assert.equal(latestTaskSteps(attempts).length,4);
assert.equal(latestTaskSteps(attempts)[0].model_id,'provider-b');
assert.equal(routeMatchesExecution({...route,steps:enriched.map((s,i)=>i===0?{...s,model_id:'provider-b'}:s)}, {steps:attempts}),true,
 'retry rows must not make a final model assignment appear mismatched');
const runReport=buildRunReport({session:sess,request:req,preview,view:{
 request_id:req.request_id,status:'completed',mode:'course_mock',steps:attempts,
 actual_total_cost_usd:null,estimated_total_cost_usd:.0001,actual_usage_complete:false,
 selected_plan:'split'},result:{request_id:req.request_id,status:'completed',final_answer:'[COURSE_MOCK] mock'}});
assert.equal(runReport.run.steps.length,5,'all attempts retained');
assert.match(runReport.run.dag_text,/T3 → T4/);
assert.equal(runReport.run.steps[1].attempt,2);
assert.equal(runReport.run.steps[0].actual_input_tokens,null);
const shell=await get('../js/components/shell.js');
assert.doesNotMatch(shell,/SYH Demo 情景模拟/);
assert.doesNotMatch(shell,/href="\.\/demo\.html"/);
const legacyPage=await get('../demo.html');
assert.match(legacyPage,/index\.html/);
console.log('DAG arrows (fan-out/fan-in), exact LY plan, step-by-model/token, retries, report links and demo removal passed');
