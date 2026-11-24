/* Formal workbench invariants. Run: node tests/smartspace-workbench.mjs */
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { buildDag, dagText } from '../js/core/dag.js';
import { routeIdentity, dedupeRoutes, routesPanelHtml, routeAnalysisHtml, evidenceLabel, taskCapabilityNotes } from '../js/core/formal-routes.js';
import { buildAnalysisReport, buildRunReport } from '../js/services/smarttoken-report.js';
import { createPreferenceRequest, preferenceRoute, routeMatchesExecution } from '../js/core/route-choice.js';
import { reportToMarkdown } from '../js/services/markdown-export.js';

const read = name => readFile(new URL(name, import.meta.url), 'utf8');

// 1. Chat page uses the formal integration, never the SYH Demo endpoints.
const chatSource = await read('../js/pages/chat-page.js');
assert.doesNotMatch(chatSource, /api\/v1\/demo/);
assert.doesNotMatch(chatSource, /demo-workbench/);
assert.match(chatSource, /formal-integration-service/);
assert.match(chatSource, /历史模拟结果/, 'legacy demo data must be labelled, not silently shown');
assert.doesNotMatch(chatSource, /明确输入资料/, 'no fixed delivery-draft boilerplate');
assert.doesNotMatch(chatSource, /交付草稿/);
const serviceSource = await read('../js/services/formal-integration-service.js');
assert.match(serviceSource, /api\/v1\/routes/);
assert.match(serviceSource, /api\/v1\/run/);
assert.match(serviceSource, /api\/v1\/runs\/'\+encodeURIComponent\(requestId\)\+'\/view/);
console.log('ok: chat workbench calls formal /api/v1/routes and /api/v1/run only');

// 2. Direct DAG is a single node without invented dependencies.
const direct = buildDag([{ subtask_id:'DIRECT', model_id:'qwen3-8b', depends_on:[] }]);
assert.equal(direct.layers.length, 1);
assert.equal(direct.layers[0][0].subtask_id, 'DIRECT');
assert.equal(direct.edges.length, 0);
console.log('ok: Direct route renders a single DAG node');

// 3. Split DAG layers follow depends_on; parallel tasks stay side by side.
const steps = [
  { subtask_id:'T1', model_id:'qwen3-8b', depends_on:[] },
  { subtask_id:'T3', model_id:'qwen3-8b', depends_on:[] },
  { subtask_id:'T2', model_id:'qwen3-8b', depends_on:['T1'] }
];
const split = buildDag(steps);
assert.equal(split.layers.length, 2);
assert.deepEqual(split.layers[0].map(n=>n.subtask_id).sort(), ['T1','T3']);
assert.deepEqual(split.edges, [{from:'T1',to:'T2'}]);
assert.match(dagText(split), /T2 .*依赖：T1/);
console.log('ok: Split DAG layering and edges come from depends_on only');

// 4. Invalid DAGs are rejected instead of silently rendered.
assert.throws(() => buildDag([
  { subtask_id:'T1', model_id:'m', depends_on:['T2'] },
  { subtask_id:'T2', model_id:'m', depends_on:['T1'] }
]), /循环依赖/);
assert.throws(() => buildDag([{ subtask_id:'T1', model_id:'m', depends_on:['T9'] }]), /依赖不存在/);
console.log('ok: cycles and missing dependencies are rejected');

// 5. Compact workbench compares three strategy lenses, without adding
// three fabricated physical allocations. The selected route shows the DAG.
const directSteps = () => [{ subtask_id:'DIRECT', model_id:'qwen3-8b', function:'完成整个任务', depends_on:[], input_tokens_est:18, output_tokens_est:20 }];
const splitSteps = () => [
  { subtask_id:'T1', model_id:'qwen3-8b', function:'计算增长率', depends_on:[], input_tokens_est:20, output_tokens_est:10 },
  { subtask_id:'T2', model_id:'qwen3-8b', function:'解释增长率', depends_on:['T1'], input_tokens_est:30, output_tokens_est:12 }
];
const route = (cost, planType='direct', steps=directSteps()) => ({
  plan_type: planType, label:'当前偏好推荐',
  estimated_total_cost_usd: cost, quality_evidence_status:'configured', steps
});
const preview = {
  routing_view_version:'1.0', request_id:'web-test', status:'ready',
  requested_routes:3, routes:[route(0.001),route(0.002,'split',splitSteps())],
  callable_model_count:1, quality_priority_differentiated:true,
  recommendations:[
    {preference:'cost_first',label:'省钱推荐',route:route(0.001), routes:[route(0.001)]},
    {preference:'balanced',label:'均衡推荐',route:route(0.001), routes:[route(0.001)]},
    {preference:'quality_first',label:'质量推荐',route:route(0.002,'split',splitSteps()),routes:[route(0.002,'split',splitSteps())]}
  ]
};
const unique = dedupeRoutes(preview);
assert.equal(unique.length,2);
assert.deepEqual(unique[0].preferences,['cost_first','balanced']);
assert.deepEqual(unique[1].preferences,['quality_first']);
const panel = routesPanelHtml(preview);
assert.equal((panel.match(/class="strategy-card/g)||[]).length,3);
assert.equal((panel.match(/data-select-preference=/g)||[]).length,3);
assert.match(panel,/省钱优先/);
assert.match(panel,/均衡推荐/);
assert.match(panel,/质量优先/);
assert.match(panel,/qwen3-8b/);
assert.match(panel,/预计 Token/);
assert.doesNotMatch(panel,/真实节省/);
const selectedSplit=routesPanelHtml(preview,{selectedPreference:'quality_first'});
assert.match(selectedSplit,/依赖关系/);
assert.match(selectedSplit,/data-node="T2"/);
console.log('ok: 3 strategies, genuine per-task Token and DAG are visible');

// 6. If the real catalog has only one route, show three preference cards
// with the same route clearly marked; never fabricate more model choices.
const singleView={...preview, planning_only:true, routes:[route(0.001)], missing_routes:2,
  recommendations:[
    {preference:'cost_first',route:route(0.001)},
    {preference:'balanced',route:route(0.001)},
    {preference:'quality_first',route:route(0.001)}
  ]};
const single=routesPanelHtml(singleView);
assert.equal((single.match(/class="strategy-card/g)||[]).length,3);
assert.equal(dedupeRoutes(singleView).length,1);
assert.match(single,/与省钱同路/);
const noGroups=routesPanelHtml({...preview,recommendations:[]});
assert.equal((noGroups.match(/class="strategy-card/g)||[]).length,3);
const routeAnalysis=routeAnalysisHtml(preview.routes[0],{
  others:dedupeRoutes(preview).slice(1),preview,prompt:'最少要花多少钱'
});
assert.match(routeAnalysis,/为什么推荐/);
assert.match(routeAnalysis,/与其他路线的差异/);
assert.deepEqual(taskCapabilityNotes('普通任务').length>0,true);
console.log('ok: shared strategies do not generate extra physical routes');

// 7. Quality evidence labels never present 0.5 as a measured accuracy.
assert.equal(evidenceLabel({ configured_evidence_complete:true, source:'catalog-v1' }), '历史质量代理');
assert.equal(evidenceLabel({ configured_evidence_complete:false, source:'demo-assumed-missing-dimensions-v1' }), '演示假设');
assert.equal(evidenceLabel({ configured_evidence_complete:false, source:null }), '未知');
const scoredRoute = { ...route(0.001), estimated_quality:0.5 };
const compactQuality=routesPanelHtml({
  ...singleView, quality_priority_differentiated:true,
  routes:[scoredRoute],
  recommendations:[{ preference:'balanced', label:'均衡推荐', routes:[scoredRoute] }]
});
assert.doesNotMatch(compactQuality,/实际回答正确率|本次正确率/);
console.log('ok: quality labels distinguish history proxy, demo assumption and unknown');

// 8. COURSE_MOCK and Provider Actual stay isolated in run reports.
const session = { id:'chat-test', title:'测试会话', messages:[{ role:'user', content:'增长率任务' }] };
const request = { request_id:'web-run-1', original_prompt:'增长率任务' };
const view = mode => ({
  execution_view_version:'1.1', request_id:'web-run-1', status:'completed', mode,
  source:{ planner:'ly_eight_head_ml', predictor:'dl-v1', usage_provenance: mode==='real_execution'?'provider':'mock' },
  selected_plan:'split', error:null, estimated_total_cost_usd:0.002,
  actual_usage_complete:false, actual_total_cost_usd:null,
  steps:[
    { subtask_id:'T1', model_id:'qwen3-8b', step_kind:'task', execution_status:'succeeded',
      depends_on:[], input_tokens_est:18, output_tokens_est:20,
      actual_input_tokens:null, actual_output_tokens:null, usage_source:'mock' },
    { subtask_id:'T2', model_id:'qwen3-8b', step_kind:'task', execution_status:'succeeded',
      depends_on:['T1'], input_tokens_est:30, output_tokens_est:12,
      actual_input_tokens:null, actual_output_tokens:null, usage_source:'mock' }
  ],
  accounting:{ journal_receipts_verified:false, ledger_accounting_consistent:true, catalog_prices_verified:true, ledger_total_cost_usd:null, ledger_overhead_cost_usd:null }
});
const mockReport = buildRunReport({
  session, request,
  result:{ request_id:'web-run-1', status:'completed', final_answer:'[COURSE_MOCK] 演示输出' },
  view:view('course_mock'), preview
});
assert.equal(mockReport.type, 'smarttoken_run');
assert.equal(mockReport.executed, true);
assert.equal(mockReport.request.request_id, 'web-run-1');
assert.equal(mockReport.run.course_mock_answer, '[COURSE_MOCK] 演示输出');
assert.equal(mockReport.run.final_answer_real, null);
assert.equal(mockReport.run.actual_total_cost_usd, null);
assert.equal(mockReport.metrics.baselineTokens, null);
assert.match(mockReport.run.dag_text, /T2 .*依赖：T1/);
assert.match(mockReport.run.preview_recompute_note, /重新计算 Top-1/);
const mockMd=reportToMarkdown(mockReport);
assert.match(mockMd,/^## [一二三四五六七八九十]+、[^\n]*路线[^\n]*(比较|对比)[^\n]*$/m);
assert.match(mockMd,/\| 路线 \| 结构 \| 采用模型 \|/);
assert.doesNotMatch(reportToMarkdown(mockReport), /优化前 Token/);
assert.match(mockReport.understanding.plan_shape, /单步|拆分/);
assert.match(mockReport.optimization.candidate_note, /候选有限/);
assert.match(mockReport.conclusion.completed.join(' '), /模拟执行/);
assert.match(mockReport.conclusion.limitations.join(' '), /未生成真实模型答案/);
const realReport = buildRunReport({
  session, request,
  result:{ request_id:'web-run-1', status:'completed', final_answer:'真实回答' },
  view:view('real_execution'), preview
});
assert.equal(realReport.run.course_mock_answer, null);
assert.equal(realReport.run.final_answer_real, '真实回答');
assert.match(reportToMarkdown(realReport), /真实执行返回的回答/);
assert.equal(realReport.run.actual_total_cost_usd, null);
assert.match(realReport.conclusion.prediction_vs_measured, /Provider Actual/);
console.log('ok: run reports keep COURSE_MOCK, actual and preview distinct');

// 9. Analysis preview reports stay marked as not executed.
const analysis = buildAnalysisReport({ session, request, preview });
assert.equal(analysis.type, 'analysis_preview');
assert.equal(analysis.executed, false);
assert.equal(analysis.request.request_id, 'web-run-1');
assert.equal(analysis.routes.length, 2);
assert.equal(analysis.metrics.baselineQuality, null);
assert.match(analysis.conclusion.prediction_vs_measured, /尚未执行任何模型调用/);
console.log('ok: analysis preview reports carry session/request linkage without execution');

// 10. Formal report center is a live task journal, not a fixed example.
const reportsSource = await read('../js/pages/reports-page.js');
assert.match(reportsSource,/reportRecordCard/);
assert.match(reportsSource,/syncReportsFromServer/);
assert.match(reportsSource,/运行记录与报告/);
assert.match(reportsSource,/report-mode/);
assert.doesNotMatch(reportsSource,/generateReport\(/);
assert.doesNotMatch(reportsSource,/18420|12960/);
const appShell=await read('../js/components/shell.js');
assert.doesNotMatch(appShell,/research-nav/);
assert.doesNotMatch(appShell,/demo\.html/);
assert.doesNotMatch(appShell,/real\.html/);
assert.doesNotMatch(appShell,/pipeline\.html/);
assert.match(appShell,/任务工作台/);
assert.match(appShell,/运行记录与报告/);
console.log('ok: official sidebar only shows workbench + reports');

// 11. The integrated site no longer exposes an independent pipeline
// or LLC prediction page; the plan-only deployment remains compatible.
const serverSource=await read('../../llm/server/index.js');
assert.match(serverSource,/SMARTTOKEN_PLAN_ONLY/);
assert.match(serverSource,/recommendations\.html/);
assert.match(serverSource,/if\(process\.env\.SMARTTOKEN_PLAN_ONLY!=='1'/);
const recommendationPage=await read('../recommendations.html');
assert.match(recommendationPage,/data-page="recommendations"/);
console.log('ok: standalone research mode remains, integrated duplicate pages redirect');

// 12. Preference selection changes the V1.0 request rather than mutating a frozen route.
const oldRequest = { request_id:'a1', original_prompt:'增长率任务', constraints:{budget_usd:0.05,quality_priority:'balanced',allow_split:true,max_subtasks:4},generation:{max_output_tokens:1024} };
const newRequest=createPreferenceRequest(oldRequest,'quality_first','a2');
assert.equal(newRequest.constraints.quality_priority,'quality_first');
assert.equal(newRequest.constraints.budget_usd,0.05);
assert.equal(newRequest.request_id,'a2');
assert.equal(oldRequest.constraints.quality_priority,'balanced');
assert.notEqual(preferenceRoute(preview,'quality_first')?.plan_type,preferenceRoute(preview,'cost_first')?.plan_type);
assert.equal(routeMatchesExecution(preview.routes[1],view('course_mock')),true);
console.log('ok: executable strategy choice is wired to priority and matched by step/model');

console.log('SmartSpace unified workbench tests passed.');
