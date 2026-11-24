/* V5.8.5: one chosen structure, a separate comparison report, and bilingual exports. */
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {dirname,resolve} from 'node:path';
import {routesPanelHtml} from '../js/core/formal-routes.js';
import {buildAnalysisReport,buildFinalPlanReport} from '../js/services/smarttoken-report.js';
import {reportToMarkdown} from '../js/services/markdown-export.js';
import {translateText} from '../js/core/i18n.js';

const session={id:'s-v585',title:'Order planning',messages:[]};
const request={request_id:'web-v585',original_prompt:'分析订单数据并报告',constraints:{quality_priority:'balanced'}};
const step=(id,model,depends_on=[])=>({subtask_id:id,model_id:model,function:`分析 ${id}`,
  depends_on,dimensions:['reasoning'],input_tokens_est:125,output_tokens_est:250,
  estimated_step_cost_usd:.001,base_input_tokens_est:125,context_transfer_tokens_est:0});
const direct={plan_type:'direct',label:'One step',steps:[step('DIRECT','deepseek-flash')],
  estimated_total_cost_usd:.002,quality_evidence_status:'incomplete'};
const split={plan_type:'split',label:'Multi-step',steps:[step('T1','claude-haiku'),step('T2','deepseek-flash',['T1'])],
  estimated_total_cost_usd:.004,quality_evidence_status:'incomplete'};
const preferences=['cost_first','balanced','quality_first'];
const preview={routing_view_version:'1.0',request_id:'web-v585',original_prompt:request.original_prompt,
  planning_only:true,routes:[direct],recommendations:preferences.map(preference=>({preference,route:direct})),
  topology_comparison_by_preference:Object.fromEntries(preferences.map(preference=>[preference,{
    selected_plan_type:'direct',selection_explanation:'route evidence incomplete',structures:{
      direct:{status:'feasible',route:direct,is_selected:true,total_task_count:1},
      split:{status:'feasible',route:split,is_selected:false,total_task_count:2}
    }}])),
  task_plan:{request_id:'web-v585',direct_task:{...direct.steps[0],instruction:'全部完成'},
    subtasks:split.steps.map(s=>({...s,instruction:s.function}))}};

const comparison=buildAnalysisReport({session,request,preview,selectedPreference:'balanced'});
const finalSplit=buildFinalPlanReport({session,request,preview,selectedPreference:'balanced',
  selectedTopology:'split',selectionMode:'structure'});
assert.equal(finalSplit.report_purpose,'final_plan');
assert.equal(finalSplit.selection.planned_route.plan_type,'split');
assert.deepEqual(finalSplit.selection.planned_route.steps.map(s=>s.model_id),['claude-haiku','deepseek-flash']);
assert.equal(finalSplit.routes.length,1);
assert.deepEqual(finalSplit.optimization.topology_comparison_by_preference,{});
assert.equal(finalSplit.task_plan,null);
const cn=reportToMarkdown(finalSplit,'zh');
assert.match(cn,/最终方案报告/);
assert.match(cn,/T1 \[claude-haiku\]/);
assert.match(cn,/T1 -> T2/);
assert.doesNotMatch(cn,/三种路线的比较与任务依赖|Direct \/ Split 两种结构的独立比较/);
assert.doesNotMatch(cn,/DIRECT \[deepseek-flash\]/);
const english=reportToMarkdown(finalSplit,'en');
assert.match(english,/Final Plan Report/);
assert.match(english,/Selected Route DAG/);
assert.match(english,/Manual selection/);
assert.doesNotMatch(english,/最终方案报告|三种路线的比较/);
assert.match(english,/分析订单数据并报告/); // source task remains unchanged
const cmpEn=reportToMarkdown(comparison,'en');
assert.match(cmpEn,/Direct\/Split Comparison/);
assert.match(cmpEn,/Alternative|DIRECT/);
const cmpZh=reportToMarkdown(comparison,'zh');
assert.match(cmpZh,/三种路线的比较与任务依赖/);

const rendered=routesPanelHtml(preview,{selectedPreference:'balanced',selectedTopology:'split',selectionMode:'structure'});
assert.match(rendered,/② Direct 与 Split 方案对比/);
assert.match(rendered,/您已手动选择 Split 作为当前规划方案，正在与 Direct 进行对比/);
assert.match(rendered,/data-dag-plan="split"/);
assert.doesNotMatch(rendered,/为什么存在 Split|附：LY 原始Split 拆分|点击切换/);
assert.match(rendered,/data-route-section="top3"/);
assert.equal(translateText('最终方案报告','en'),'Final Plan Report');
assert.equal(translateText('您已手动选择 Split 作为当前规划方案，正在与 Direct 进行对比。','en'),
  'You selected Split as the current plan; comparing it with Direct.');
assert.equal(translateText('分析订单数据并报告','en'),'分析订单数据并报告');
assert.equal(translateText('任务报告','zh'),'任务报告');
const here=dirname(fileURLToPath(import.meta.url));
const shell=readFileSync(resolve(here,'../js/components/shell.js'),'utf8');
const chat=readFileSync(resolve(here,'../js/pages/chat-page.js'),'utf8');
const css=readFileSync(resolve(here,'../css/chat.css'),'utf8');
assert.match(shell,/id="language-toggle"/);
assert.match(chat,/data-action="final-plan-report"/);
assert.match(chat,/refreshFinalReport\(messageId\)/);
assert.match(css,/\.composer-region\.has-result\.collapsed \.composer/);
console.log('V5.8.5: two reports, selected Direct/Split, bilingual exports, compact composer contracts PASS');
