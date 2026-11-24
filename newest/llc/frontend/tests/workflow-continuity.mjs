/** Integration regression for a unified task with 3 comparable preferences and linked records.
 * Uses only in-memory browser storage; does NOT simulate actual provider usage. */
import assert from 'node:assert/strict';
import {createSession,appendMessage,getSession,getReports,getReportForSession,upsertReport,getReportForRequest} from '../js/core/store.js';
import {STRATEGIES,createPreferenceRequest,preferenceRoute,routeMatchesExecution} from '../js/core/route-choice.js';
import {buildAnalysisReport,buildRunReport,buildFailedRunReport} from '../js/services/smarttoken-report.js';
import {reportToMarkdown} from '../js/services/markdown-export.js';

const mem=new Map();
globalThis.localStorage={getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,String(v)),removeItem:k=>mem.delete(k)};
assert.equal(getReports().length,0,'new users do not see a fake seeded report');
const sess=createSession();
const task='计算销售额从100增长到120的增长率，并解释结果。';
appendMessage(sess.id,'user',task);
const session=getSession(sess.id);
const request={schema_version:'1.0',request_id:'web123',original_prompt:task,
 constraints:{budget_usd:0.05,quality_priority:'balanced',max_subtasks:4,allow_split:true},
 generation:{temperature:0.2,max_output_tokens:1024}};
const step=(sid,depends_on=[])=>({subtask_id:sid,model_id:'qwen3-8b',function:'执行子任务',depends_on,
 input_refs:['original_prompt'],input_tokens_est:32,output_tokens_est:72,quality_evidence:[]});
const route=(plan_type,label,steps,cost)=>({plan_type,label,steps,estimated_total_cost_usd:cost,
 estimated_total_tokens:steps.reduce((n,s)=>n+s.input_tokens_est+s.output_tokens_est,0),
 quality_evidence_status:'incomplete',estimated_quality:null});
const cheap=route('direct','Direct 模型', [step('DIRECT')],0.00001);
const split=route('split','Split 两步',[step('T1'),step('T2',['T1'])],0.000015);
const preview={routing_view_version:'1.0',request_id:request.request_id,status:'ready',routes:[cheap,split],
 callable_model_count:1,quality_priority_differentiated:false,
 recommendations:STRATEGIES.map(st=>({preference:st.key,routes:[cheap,split]}))};
assert.equal(STRATEGIES.length,3);
assert(STRATEGIES.every(s=>preferenceRoute(preview,s.key)===cheap),
 'distinct preferences may honestly produce the same candidate route');
const analysis=buildAnalysisReport({session,request,preview,selectedPreference:'balanced'});
upsertReport(analysis);
assert.equal(getReports().length,1);
assert.equal(getReportForSession(sess.id).id,analysis.id);
assert.equal(getReportForRequest('web123').id,analysis.id);
const revised=buildAnalysisReport({session,request,preview,selectedPreference:'quality_first',
 reportId:analysis.id,createdAt:analysis.createdAt});
upsertReport(revised);
assert.equal(getReports().length,1,'strategy change updates same analysis instead of creating an orphan');
assert.equal(getReportForSession(sess.id).selection.preference,'quality_first');
const chosenRequest=createPreferenceRequest(request,'quality_first','web124');
assert.equal(chosenRequest.schema_version,'1.0');
assert.equal(chosenRequest.constraints.quality_priority,'quality_first');
assert.equal(request.constraints.quality_priority,'balanced','selection must not mutate initial request');
const view={execution_view_version:'1.1',request_id:'web124',status:'completed',mode:'course_mock',
 selected_plan:'direct',source:{planner:'ly',predictor:'llc',usage_provenance:'mock'},
 estimated_total_cost_usd:cheap.estimated_total_cost_usd,actual_total_cost_usd:null,actual_usage_complete:false,
 steps:[{subtask_id:'DIRECT',model_id:'qwen3-8b',step_kind:'task',execution_status:'succeeded',
 depends_on:[],input_tokens_est:32,output_tokens_est:72,actual_input_tokens:null,actual_output_tokens:null,usage_source:'mock'}]};
assert.equal(routeMatchesExecution(cheap,view),true);
const run=buildRunReport({session,request:chosenRequest,preview,
 selectedPreview:preview,selectedPreference:'quality_first',previewRequestId:'web123',
 view,result:{request_id:'web124',status:'completed',final_answer:'[COURSE_MOCK] 示例'}});
upsertReport(run);
assert.equal(getReports().length,2);
assert.equal(getReportForRequest('web124').id,run.id);
assert.equal(run.selection.execution_request_id,'web124');
assert.equal(run.request.preview_request_id,'web123');
assert.equal(run.run.actual_total_cost_usd,null);
const runMd=reportToMarkdown(run);
assert.match(runMd,/^## [一二三四五六七八九十]+、[^\n]*路线[^\n]*(比较|对比)[^\n]*$/m);
assert.match(runMd,/\| 路线 \| 结构 \| 采用模型 \|/);
assert.match(runMd,/^## [一二三四五六七八九十]+、执行与证据$/m);
assert.match(runMd,/COURSE_MOCK|模拟输出|模拟执行/);
assert(!reportToMarkdown(run).includes('优化前 Token'));
const fail=buildFailedRunReport({session,request:createPreferenceRequest(request,'cost_first','web125'),
 preview,selectedPreference:'cost_first',error:'后端已接收但无法核验',previewRequestId:'web123'});
upsertReport(fail);
assert.equal(getReports().length,3);
assert.equal(fail.run.actual_total_cost_usd,null);
assert.match(reportToMarkdown(fail),/执行异常/);
console.log('Unified task: 3 preferences, same-route honesty, selected V1.0 run, analysis + run + failure records PASSED');
