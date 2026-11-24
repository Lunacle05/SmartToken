/** Stable route/report contracts across current and historical planning previews. */
import assert from 'node:assert/strict';
import {routesPanelHtml} from '../js/core/formal-routes.js';
import {buildAnalysisReport} from '../js/services/smarttoken-report.js';
import {reportToMarkdown} from '../js/services/markdown-export.js';

const task=(id,model,depends_on=[])=>({
  subtask_id:id,model_id:model,function:`订单分析 ${id}`,depends_on,
  input_tokens_est:90,output_tokens_est:110,dimensions:['reasoning'],quality_evidence:[]
});
const direct={plan_type:'direct',label:'单步',steps:[task('DIRECT','deepseek-flash')],
  estimated_total_cost_usd:.002,quality_evidence_status:'incomplete'};
const split={plan_type:'split',label:'拆分',steps:[task('T1','model-a'),task('T2','model-b',['T1'])],
  estimated_total_cost_usd:.006,quality_evidence_status:'incomplete'};
const preferences=['cost_first','balanced','quality_first'];
const preview={routing_view_version:'1.0',planning_only:true,request_id:'contract-test',
  routes:[direct],recommendations:preferences.map(preference=>({preference,route:direct})),
  task_plan:{request_id:'contract-test',direct_task:{...direct.steps[0],instruction:'订单分析'},
    subtasks:split.steps.map(step=>({...step,instruction:step.function}))}};
const sections=['strategies','topology','dag','top3'];
function ordered(html){
  const at=sections.map(s=>html.indexOf(`data-route-section="${s}"`));
  assert(at.every(n=>n>=0),`missing route panel: ${at}`);
  assert(at.every((n,i)=>i===0||n>at[i-1]),`panel ordering: ${at}`);
}
const legacy=routesPanelHtml(preview,{selectedPreference:'balanced'});
ordered(legacy);
assert.match(legacy,/这条旧规划没有保存两种结构的独立结果/);
assert.match(legacy,/data-active-plan="direct"/);
assert.doesNotMatch(legacy,/data-select-topology="split"/);
const compared=structuredClone(preview);
compared.topology_comparison_by_preference=Object.fromEntries(preferences.map(pref=>[
  pref,{selected_plan_type:'direct',selection_explanation:'缺少同尺度最终质量证据，按成本决胜',
    structures:{
      direct:{plan_type:'direct',status:'feasible',route:direct,is_selected:true},
      split:{plan_type:'split',status:'feasible',route:split,is_selected:false}
    }}
]));
const modern=routesPanelHtml(compared,{selectedPreference:'quality_first'});
ordered(modern);
assert.match(modern,/data-select-topology="split"/);
const manual=routesPanelHtml(compared,{selectedPreference:'quality_first',
  selectedTopology:'split',selectionMode:'structure'});
ordered(manual);
assert.match(manual,/data-active-plan="split"/);
assert.match(manual,/data-node="T2"/);
assert.doesNotMatch(manual.slice(manual.indexOf('data-route-section="dag"'),manual.indexOf('data-route-section="top3"')),/data-node="DIRECT"/);

const report=buildAnalysisReport({session:{id:'sid',title:'订单分析',messages:[]},
  request:{request_id:'contract-test',original_prompt:'订单分析',constraints:{quality_priority:'quality_first'}},
  preview:compared,selectedPreference:'quality_first',selectedTopology:'split',selectionMode:'structure'});
const md=reportToMarkdown(report);
assert.match(md,/^## [一二三四五六七八九十]+、[^\n]*路线[^\n]*(比较|对比)[^\n]*$/m);
assert.match(md,/Direct \/ Split 两种结构的独立比较/);
assert.match(md,/\| 路线 \| 结构 \| 采用模型 \|/);
assert.match(md,/手动|manual_structure_preview/);
console.log('V5.8.4.1: stable module order, legacy fallback, manual Split and MD report contract PASS');
