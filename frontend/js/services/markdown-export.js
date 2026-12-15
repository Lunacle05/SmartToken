/**
 * Markdown report serializer.
 * The same structured report object is used by the UI and by both exporters.
 */
import {displayCost as formatCost,currencyNote} from '../core/cost-display.js';
import {materialDisplayCopy} from '../core/material-display.js';
let exportLanguage='zh';
const displayCost=(value,basis)=>formatCost(value,basis,exportLanguage);
import {getLanguage} from '../core/i18n.js';
import {historicalObservationSummary,planningScoreText} from './candidate-evidence-view.js';
import {materialMarkdown} from '../core/material-provenance.js';
import { formatDate, formatNumber, metricPercent, makeReportFilename } from '../core/utils.js';
import { downloadBlob } from './download.js';
import {selectedCandidateEvidence,officialBenchmarkFacts} from './evidence-summary.js';
import {candidateStatusText,dimensionName,evidenceStatusText} from './candidate-evidence-view.js';
import {isConversationReport,reportPreviewFromAnalysis} from './conversation-report.js';
import {STRATEGIES,routeSignature} from '../core/route-choice.js';

function modeName(mode) { return ({course_mock:'模拟执行',mock:'模拟执行',real_execution:'真实执行'})[mode] || '未核验'; }

function semanticPlannerMarkdown(report,language='zh') {
  const d=report.planning_diagnostics;
  if(!d?.llm_applied&&!d?.llm_attempted)return [];
  const en=language==='en',usage=d.planner_usage||{};
  return ['### '+(en?'LLM Semantic Planning':'LLM 语义规划'),'',
    '- '+(en?'Planner model':'规划模型')+': '+d.model,
    ...(!d.llm_applied?['- '+(en?'Planning failed validation or was unavailable; the ML plan was retained.':'LLM 规划未通过校验或暂不可用，已保留 ML 计划。')]:[]),
    '- '+(en?'Pipeline: LLM planning → ML classification → DL token forecasts → Optimization.':'流程：LLM 规划 → ML 分类 → DL Token 预测 → Optimization。'),
    '- '+(en?'Planning-model input/output tokens (Ollama reported)':'规划模型输入/输出 Token（Ollama 回执）')+': '+(usage.input_tokens??'?')+' / '+(usage.output_tokens??'?'),
    '- '+(en?'Cached plan':'复用已缓存计划')+': '+String(!!d.cache_hit),
    ...((d.missing_inputs||[]).length?['- '+(en?'Required before execution':'执行前需补充')+': '+d.missing_inputs.join('; ')]:[]),
    '- '+(en?'Local LLM planning is recorded separately from candidate-model task execution. GPU/instance operating costs are separate from route estimates.':'本地 LLM 规划记录与候选模型任务执行分别记录。GPU/实例运行成本独立于路线预计费用。'),''];
}

function smarttokenSections(report) {
  if(!report.understanding)return [];
  const u=report.understanding,opt=report.optimization,con=report.conclusion,run=report.run;
  return [
    '## 七、任务理解','',
    `- 任务摘要：${u.task_summary}`,
    `- ML 分类维度：${(u.dimensions||[]).join('、')||'未分类'}`,
    `- Direct / Split：${u.plan_shape||u.plan_type||'未知'}`,
    ...(u.dag_text?['','```text',u.dag_text,'```','']:[]),
    '## 八、候选与优化','',
    `- 当前可调用模型：${opt.callable_model||'未知'}`,
    opt.candidate_note?`- ${opt.candidate_note}`:'',
    `- 排序依据：${opt.ranking_basis||'证据不足'}`,
    '',
    ...(opt.routes||[]).flatMap(r=>[
      `### ${r.label}（${r.plan_type}）`,
      '',
      `- 完整预计费用：${displayCost(r.estimated_total_cost_usd,r)} · 质量证据：${r.quality_evidence_status||'未知'}`,
      ...(r.steps||[]).map(s=>`- ${s.subtask_id} → ${s.model_id} · 预计 ${s.input_tokens_est??'—'}/${s.output_tokens_est??'—'} Token · 依赖 ${(s.depends_on||[]).join('、')||'无'}`),
      ''
    ]),
    ...(opt.differences||[]).map(d=>`- ${typeof d==='string'?d:d.label+'：'+d.note}`),
    '',
    '## 九、执行情况','',
    run?[
      `- 模式：${modeName(run.mode)} · 状态：${run.status} · 正式选路：${run.selected_plan||'未知'}（/run 重新计算 Top-1）`,
      '',
      '| 步骤 | 模型 | 状态 | 预计输入 | 预计输出 | Actual 输入 | Actual 输出 | 来源 |',
      '| --- | --- | --- | ---: | ---: | --- | --- | --- |',
      ...(run.steps||[]).map(s=>`| ${s.subtask_id} | ${s.model_id} | ${s.execution_status} | ${s.input_tokens_est??'—'} | ${s.output_tokens_est??'—'} | ${s.actual_input_tokens===null?'未知':s.actual_input_tokens} | ${s.actual_output_tokens===null?'未知':s.actual_output_tokens} | ${s.usage_source} |`),
      ''
    ]:['尚未执行模型任务；不虚构执行日志。',''],
    '## 十、结论与限制','',
    ...((con.completed||[]).map(c=>`- 已完成：${c}`)),
    `- 预测与测量：${con.prediction_vs_measured||''}`,
    ...((con.limitations||[]).map(l=>`- 限制：${l}`)),
    ''
  ].filter(part=>part!==undefined).flat();
}

function analysisAppendix(report) {
  const a=report.analysis;
  if(!a?.subtasks?.length)return [];
  const parts=[
    '## 七、ML 任务拆分与 DL Token 预测（附录）',
    '',
    `- Prompt ID: ${a.prompt_id}`,
    `- Planning method: ${a.planning_method}`,
    `- Execution status: ${a.execution_status||'not_started'}`,
    '',
    '### ML 计划',
    ''
  ];
  for(const step of a.subtasks) {
    parts.push(
      `#### ${step.step_id} · Step ${step.order}`,
      '',
      `- 能力维度：${(step.dimensions||[]).join(', ')}`,
      `- depends_on：${(step.depends_on||[]).join(', ')||'无'}`,
      `- prompt_template：`,
      '',
      '```text',
      step.prompt_template,
      '```',
      ''
    );
  }
  parts.push('### DL 输出 Token 预测（不是实际 Token）','');
  if(!(a.estimates||[]).length)parts.push('尚未接入 DL 预测。');
  else parts.push(
    '| step_id | model_id | 预测输出 Token | 预计输入 Token | 阶段 |',
    '| --- | --- | ---: | ---: | --- |',
    ...a.estimates.map(item=>
      `| ${item.step_id} | ${item.model_id} | ${item.predicted_output_tokens} | ${item.estimated_input_tokens??'待计算'} | ${item.phase||'pre_execution'} |`
    )
  );
  parts.push('','> 预测与真实 usage 必须分别保存。含上游依赖的任务需要在执行后使用下游模型 Tokenizer 重新计数。','');
  return parts;
}
function historicalMetricText(row,language='zh') {
  const planning=planningScoreText(row,language);
  if(planning)return planning;
  const observation=historicalObservationSummary(row);
  if(!observation.observedCount)return '';
  const en=language==='en';
  const label=observation.protocolRecognized
    ?(en?'Historical matched-training benchmark':'历史匹配训练基准')
    :(en?'Historical training observations (protocol unverified)':'历史训练观测（协议待核验）');
  return label+(en?': ':'：')+Object.entries(observation.scores)
    .map(([dim,value])=>`${en?dim:dimensionName(dim)} ${value.toFixed(4)} (0–1)`).join('; ');
}

function formalReportMarkdown(r) {
  const sel=r.selection||{},planned=sel.planned_route||{},run=r.run;
  const money=(n,basis)=>displayCost(n,basis);
  const tokenSum=(planned.steps||[]).reduce((sum,s)=>sum+(s.input_tokens_est||0)+(s.output_tokens_est||0),0);
  const rows=selectedCandidateEvidence(r); // backend-ranked top-3 only
  const safeCell=(v)=>String(v??'—').replace(/\|/g,'\\|').replace(/[\r\n]+/g,' ');
  const metricText=(row)=>[historicalMetricText(row),Object.entries(row.independent_benchmark_scores||{})
    .map(([d,v])=>`LiveBench ${dimensionName(d)} ${Number(v).toFixed(1)}/100`).join('；')].filter(Boolean).join('；')||'暂无可比观测';
  return [
    `# ${r.title}`,'',
    '> SmartToken · 仅作任务规划与模型分配，不代表已执行各子任务','',currencyNote('zh'),'',
    `- 生成时间：${formatDate(r.createdAt)}`,
    `- 阶段：${run?.status||'已规划 / 未执行'}`,'',
    '## 一、本次用户任务','',r.task_prompt||r.understanding?.task_summary||'未保存任务文本','',
    ...semanticPlannerMarkdown(r,'zh'),
    '## 二、选中的总路线 · 模型分工','',
    `- 优化偏好：${sel.label||'未选择'}`,
    `- 路线结构：${planned.plan_type||'未确定'}`,
    `- 采用模型：${[...new Set((planned.steps||[]).map(s=>s.model_id))].join('、')||'尚未分配'}`,
    `- 完整预计费用：${money(planned.estimated_total_cost_usd,planned)}`,
    `- 预计 Token：${tokenSum}（输入+输出，预测值）`,'',
    '| 任务 | 本路线采用模型 | 任务内容 | 依赖 | 预计输入 / 输出 Token |',
    '| --- | --- | --- | --- | ---: |',
    ...(planned.steps||[]).map(s=>`| ${safeCell(s.subtask_id)} | ${safeCell(s.model_id)} | ${safeCell(s.function)} | ${safeCell((s.depends_on||[]).join('、')||'无')} | ${s.input_tokens_est??'未知'} / ${s.output_tokens_est??'未知'} |`),'',
    '## 三、各 Task 前三名模型对比（含已选模型）','',
    rows.some(c=>planningScoreText(c))?'> 每步展示已选模型及最多两个预算内备选；规划分含估计值，不代表答案准确率。':'> 每步只展示本方案已选模型及最多两个预算内备选。LiveBench 同版本分项是研究性成绩，尚不构成质量门槛认证。','',
    rows.some(c=>planningScoreText(c))?'| 任务 | 序位 | 模型 | 任务能力 | 规划分（含估计） | 预计费用 RMB |':'| 任务 | 序位 | 模型 | 任务能力 | 相关维度观测（各自原始尺度） | 预计费用 RMB |',
    '| --- | --- | --- | --- | --- | ---: |',
    ...rows.map(c=>`| ${safeCell(c.subtaskId)} | ${c.is_selected?'✓ 本路线采用':`备选 ${c.rank||''}`} | ${safeCell(c.model_id)} | ${safeCell((c.all_task_dimensions||[]).map(dimensionName).join('、')||'未标注')} | ${safeCell(metricText(c))} | ${displayCost(c.estimated_cost_usd,c)} |`),'',
    ...(rows.length&&rows.every(c=>planningScoreText(c))?[
      '### 规划评分说明','',
      '规划分用于模型选择，含估计值，不代表答案准确率。费用为预测，不是账单。','',
    ]:rows.length?[
      '### 主要评测来源与适用条件','',
      ...rows.flatMap(c=>[
        `**${c.subtaskId} · ${c.model_id}** · ${c.is_selected?'已采用':'备选'} · ${candidateStatusText(c.planning_status)}`,
        ...(historicalMetricText(c)?[`- ${historicalMetricText(c)}；仅供研究性比较，不代表真实答案正确率。`,
          `- 共同题目协议：${c.historical_observation_protocol||'未核验'}`]:[]),
        ...(Object.keys(c.independent_benchmark_scores||{}).length?
          [`- LiveBench v1 2026-06-25：${metricText(c)}；评测配置 ${c.independent_evaluated_label||'待核实'}；${c.independent_benchmark_source_url||'未提供来源'}`]:[]),
        ...officialBenchmarkFacts(c).map(b=>`- ${dimensionName(b.dimension)}：${b.metric||evidenceStatusText(b.status)}${b.url?` · 来源：${b.url}`:''}`),'']),
      '- 未公布、版本不符或不同口径的成绩不按零分处理；不可比较的分数不用于宣称质量最优。',
      '- 所有费用都基于历史报价与 DL Token 代理预测，实际调用和真实账单均未发生。',''
    ]:['当前没有可核查的任务候选评分。','']),
    '### Direct / Split 两种结构的独立比较','',
    ...(['cost_first','balanced','quality_first'].flatMap(pref=>{
      const compared=r.optimization?.topology_comparison_by_preference?.[pref];
      if(!compared?.structures)return [];
      const names={cost_first:'省钱优先',balanced:'均衡推荐',quality_first:'质量优先'};
      return [
        `**${names[pref]}** · 当前采用 ${compared.selected_plan_type||'无可行路线'}`,
        `- 选择依据：${compared.selection_explanation||'未提供'}`,
        ...(['direct','split'].map(kind=>{
          const option=compared.structures[kind]||{};
          if(!option.route)return `- ${kind}：不可行或未提供；${option.reason||'原因未知'}`;
          return `- ${kind}：${option.is_selected?'已采用':'可行备选'}；费用 ${money(option.route.estimated_total_cost_usd,option.route)}；模型分工 ${(option.route.steps||[]).map(s=>s.subtask_id+'→'+s.model_id).join('、')}；历史质量已核验任务 ${option.verified_quality_task_count??0}/${option.total_task_count??0}`;
        })),
        '- Direct 与 Split 的任务集合不同，这不是最终答案质量对比。',''
      ];
    })),
    '## 四、三种路线的比较与任务依赖','',
    '| 路线 | 结构 | 采用模型 | 预计费用 | 质量证据 | 对应偏好 |',
    '| --- | --- | --- | --- | --- | --- |',
    ...(r.routes||[]).map(route=>`| ${safeCell(route.label||'路线')} | ${safeCell(route.plan_type)} | ${safeCell((route.steps||[]).map(s=>s.model_id).join(' / '))} | ${money(route.estimated_total_cost_usd,route)} | ${safeCell(route.quality_evidence_status||'未知')} | ${safeCell((route.preferences||[]).join(', ')||'未标明')} |`),'',
    ...(r.routes||[]).flatMap(route=>[`### ${safeCell(route.label||'路线')}`,'',
      '```text',route.dag_text||'无 DAG','```','']),
    '## 五、执行与证据','',
    ...(run?[`- 状态：${run.status}，模式：${modeName(run.mode)}`,
      `- 正式选路：${run.selected_plan||'未知'}`,
      `- Provider Actual 费用：${run.actual_usage_complete?money(run.actual_total_cost_usd):'未知（未获得完整回执）'}`,
      ...(run.error?[`- 执行异常：${run.error}`]:[]),
      ...(run.final_answer_real?[`- 真实执行返回的回答：${run.final_answer_real}`]:[]),'']:
      ['- 本次仅规划，未调用模型执行子任务，也没有真实 Usage。','']),
    '## 六、结论与限制','',
    ...(r.conclusion?.completed||[]).map(t=>`- 已完成：${t}`),
    ...(r.conclusion?.limitations||[]).map(t=>`- 限制：${t}`),'',
    r.methodology||'规划预测与真实模型执行必须分别记录。','','---','SmartToken · Quality first. Token smart.',''
  ].join('\n');
}


/** Final plan uses only the currently selected route. We deliberately omit
 * all strategy alternatives and do not invent execution receipts. */
export function finalPlanMarkdown(report,language='zh') {
  exportLanguage=language;report=materialDisplayCopy(report);
  const en=language==='en';
  const route=report.selection?.planned_route;
  const steps=route?.steps||[];
  const tr=(zh,enValue)=>en?enValue:zh;
  const task=report.task_prompt||'';
  const cost=displayCost(route?.estimated_total_cost_usd,route);
  const input=steps.every(s=>Number.isSafeInteger(s.input_tokens_est))
    ?steps.reduce((v,s)=>v+s.input_tokens_est,0):null;
  const output=steps.every(s=>Number.isSafeInteger(s.output_tokens_est))
    ?steps.reduce((v,s)=>v+s.output_tokens_est,0):null;
  const safeCell=x=>String(x??'—').replace(/\|/g,'\\|').replace(/[\r\n]+/g,' ');
  const nodes=steps.map(s=>`${s.subtask_id} [${s.model_id}]`).join(' · ');
  const edges=steps.flatMap(s=>(s.depends_on||[]).map(dep=>dep+' -> '+s.subtask_id));
  return [
    '# SmartToken · '+tr('最终方案报告','Final Plan Report'),'',
    '> '+tr('仅记录当前选定的规划，未调用候选模型执行任务。','Selected plan only. Candidate models have not executed the task.'),'',
    '## 1. '+tr('用户任务','Task'),'',task,'',
    ...materialMarkdown(report.materials,language),
    ...semanticPlannerMarkdown(report,language),
    '## 2. '+tr('最终选定路线','Final Selected Route'),'',
    '- '+tr('策略参考','Strategy reference')+': '+(en?({balanced:'Balanced',quality_first:'Quality First',cost_first:'Cost First'}[report.selection?.preference]||'Balanced'):(report.selection?.label||'均衡推荐')),
    '- '+tr('结构','Structure')+': '+(route?.plan_type==='split'?'Split':'Direct'),
    '- '+tr('选中来源','Selection mode')+': '+(report.selection?.selection_mode==='manual_structure_preview'?tr('手动选择','Manual selection'):tr('策略推荐','Strategy recommendation')),
    '- '+tr('预计费用','Estimated cost')+': '+cost,
    '- '+tr('预计输入 Token','Estimated input tokens')+': '+(input??tr('未知','Unknown')),
    '- '+tr('预计输出 Token','Estimated output tokens')+': '+(output??tr('未知','Unknown')),'',
    '## 3. '+tr('任务与模型分工','Task & Model Assignment'),' ',
    '| '+tr('任务','Task')+' | '+tr('采用模型','Selected model')+' | '+tr('任务内容','Task details')+' | '+tr('依赖','Dependencies')+' | '+tr('输入/输出 Token','Input/Output tokens')+' | '+tr('预计费用','Estimated cost')+' |',
    '| --- | --- | --- | --- | ---: | ---: |',
    ...steps.map(st=>`| ${safeCell(st.subtask_id)} | ${safeCell(st.model_id)} | ${safeCell(st.function||st.instruction)} | ${safeCell((st.depends_on||[]).join(', ')||tr('无','None'))} | ${st.input_tokens_est??'?'} / ${st.output_tokens_est??'?'} | ${displayCost(st.estimated_step_cost_usd??st.base_task_cost_est_usd,route)} |`),'',
    ...steps.filter(st=>planningScoreText(st,language)).map(st=>'- '+st.subtask_id+' · '+planningScoreText(st,language)),
    '', '## 4. '+tr('所选路线 DAG','Selected Route DAG'),'',
    '```text',nodes||tr('无可用路线','No route available'),
    ...edges.length?edges:[tr('无前置依赖（Direct 或独立任务）','No dependency edges (Direct or independent tasks)')],
    '```','',
    '## 5. '+tr('数据说明与限制','Data Notes & Limitations'),'',
    '- '+currencyNote(language),'',
    '- '+tr('所有 Token 与费用为规划预测值。','Token and cost figures are estimates, not actual provider usage.'),
    '- '+tr('模型选择不等于实际答案质量已验证。','The selected model is not a validated guarantee of answer quality.'),
    '- '+tr('没有生成候选模型的任务回答或任务执行用量回执。','No candidate-model task answers or task-execution receipts were generated.'),'',
    '---','SmartToken · Quality first. Token smart.',''
  ].join('\n');
}

/** English comparison/execution report. Evidence values and original user text
 * remain untouched so that translations cannot misrepresent source material. */
function formalReportEnglish(report) {
  const route=report.selection?.planned_route||{}, steps=route.steps||[],run=report.run;
  const rows=selectedCandidateEvidence(report);
  const cost=x=>displayCost(x?.estimated_total_cost_usd,x);
  const safe=x=>String(x??'—').replace(/\|/g,'\\|').replace(/[\r\n]+/g,' ');
  const perTask=steps.map(s=>`| ${safe(s.subtask_id)} | ${safe(s.model_id)} | ${safe(s.function)} | ${safe((s.depends_on||[]).join(', ')||'None')} | ${s.input_tokens_est??'?'} / ${s.output_tokens_est??'?'} |`);
  const compared=Object.entries(report.optimization?.topology_comparison_by_preference||{})
    .flatMap(([pref,cmp])=>!cmp?.structures?[]:[
      `### ${({cost_first:'Cost First',balanced:'Balanced',quality_first:'Quality First'})[pref]||pref}`,
      `Original recommendation: ${cmp.selected_plan_type||'Unknown'}`,
      ...['direct','split'].map(kind=>{
        const r=cmp.structures[kind]?.route;
        return `- ${kind.toUpperCase()}: ${r?`${cost(r)} · ${r.steps.map(s=>s.subtask_id+' -> '+s.model_id).join(', ')}`:'Unavailable'}`;
      }),'']);
  const otherRoutes=(report.routes||[]).map(r=>
    `- ${r.plan_type} · ${cost(r)} · ${(r.steps||[]).map(s=>s.subtask_id+' -> '+s.model_id).join(', ')}`);
  return [
    '# SmartToken · Task Report','',
    '> Planning and execution evidence are recorded separately. Estimates are not actual usage.','',
    '## 1. User Task','',report.task_prompt||'Unavailable','',
    ...semanticPlannerMarkdown(report,'en'),
    '## 2. Current Plan','',
    `- Strategy: ${({cost_first:'Cost First',balanced:'Balanced',quality_first:'Quality First'})[report.selection?.preference]||'Balanced'}`,
    `- Structure: ${route.plan_type||'Unknown'}`,
    `- Selection: ${report.selection?.selection_mode==='manual_structure_preview'?'Manual structure preview':'Strategy recommendation'}`,
    `- Estimated cost: ${cost(route)}`,'',
    '| Task | Model | Description | Depends on | Est. Input/Output Tokens |',
    '| --- | --- | --- | --- | ---: |',...perTask,'',
    '## 3. Top 3 Model Evidence by Task','',
    rows.some(row=>planningScoreText(row))?'| Task | Model | Role | Planning scores (include estimates) | Est. USD |':'| Task | Model | Role | Same-protocol evidence | Est. USD |',
    '| --- | --- | --- | --- | ---: |',
    ...rows.map(row=>`| ${safe(row.subtaskId)} | ${safe(row.model_id)} | ${row.is_selected?'Selected':'Alternative'} | ${safe([historicalMetricText(row,'en'),Object.entries(row.independent_benchmark_scores||{}).map(([dim,v])=>'LiveBench '+dim+' '+Number(v).toFixed(1)+'/100').join('; ')].filter(Boolean).join('; ')||'Not available')} | ${displayCost(row.estimated_cost_usd,row)} |`),'',
    ...rows.filter(row=>!planningScoreText(row)&&historicalObservationSummary(row).observedCount).map(row=>
      `- ${safe(row.model_id)} matched-cohort protocol: ${safe(row.historical_observation_protocol||'Unverified')}. Training observations are for research comparison, not validated answer accuracy.`),'',
    '## 4. Strategy and Direct/Split Comparison','',...compared,
    '### Physically Recommended Routes',...otherRoutes,'',
    '## 5. Execution / Evidence','',
    run?`Status: ${run.status}; mode: ${run.mode}; provider actual cost: ${run.actual_usage_complete?displayCost(run.actual_total_cost_usd):'Unknown (receipt unavailable)'}`:
      'Planning preview only; candidate models have not executed the task and no task-execution usage was measured.','',
    '## 6. Limitations','',
    '- Estimated tokens and prices are not actual provider receipts.',
    '- Benchmark observations do not guarantee the quality of the final response.',
    rows.some(row=>planningScoreText(row))?'- Planning scores include explicit estimates; unsupported capabilities remain excluded.':'- Unmeasured dimensions are unknown, not zero.','',
    '---','SmartToken · Quality first. Token smart.',''
  ].join('\n');
}
function genericReportEnglish(report) {
  return [
    '# SmartToken · Optimization Report','',
    '## 1. Summary','',report.summary||'Unavailable','',
    '## 2. Measurements','',
    `- Baseline tokens: ${report.metrics?.baselineTokens??'Unknown'}`,
    `- Optimized tokens: ${report.metrics?.optimizedTokens??'Unknown'}`,'',
    '## 3. Findings','',...(report.findings||[]).map(f=>'- '+f),'',
    '## 4. Recommendations','',...(report.recommendations||[]).flatMap(r=>[
      '### '+r.title,r.reason||'',...(r.steps||[]).map(x=>'- '+x),'']),'',
    '## 5. Methodology','',report.methodology||'No verified usage available.',''
  ].join('\n');
}

function conversationRouteDetails(report,language) {
  const en=language==='en',tr=(zh,english)=>en?english:zh;
  const preview=reportPreviewFromAnalysis(report),routes=new Map();
  const remember=route=>{
    if(!route)return tr('不可用','Unavailable');
    const key=routeSignature(route);
    if(!routes.has(key))routes.set(key,route);
    return `${route.plan_type==='split'?'Split':'Direct'} · ${displayCost(route.estimated_total_cost_usd,route)} · ${(route.steps||[]).map(step=>step.subtask_id+' → '+step.model_id).join(', ')}`;
  };
  const safe=value=>String(value??'—').replace(/\|/g,'\\|').replace(/[\r\n]+/g,' ');
  const parts=['### '+tr('三种策略与 Direct / Split 完整明细','All Strategies and Direct / Split Details'),''];
  for(const {key,name} of STRATEGIES){
    const label=en?({cost_first:'Cost First',balanced:'Balanced',quality_first:'Quality First'})[key]:name;
    const recommendation=preview.recommendations.find(item=>item.preference===key)?.route;
    const compared=preview.topology_comparison_by_preference?.[key];
    parts.push('#### '+label,'','- '+tr('策略推荐','Strategy recommendation')+': '+remember(recommendation));
    if(compared?.selection_explanation)parts.push('- '+tr('选择依据','Selection basis')+': '+compared.selection_explanation);
    for(const kind of ['direct','split']){
      const option=compared?.structures?.[kind];
      parts.push('- '+(kind==='direct'?'Direct':'Split')+': '+(option?.route?remember(option.route):tr('未保存独立结果','Independent result not saved'))+(option?.reason?' · '+option.reason:''));
      const shortlist=preview.candidate_top3_by_preference_and_topology?.[key]?.[kind]||
        (preview.candidate_top3_by_preference?.[key]?.plan_type===kind?preview.candidate_top3_by_preference[key]:null);
      if(option?.route&&shortlist){
        const evidence=selectedCandidateEvidence({...report,selection:{...report.selection,preference:key,planned_route:option.route},
          optimization:{...report.optimization,candidate_top3_by_preference:{[key]:shortlist}}});
        if(evidence.length)parts.push('',
          '| '+[tr('任务','Task'),tr('候选模型','Candidate model'),tr('采用状态','Role'),tr('规划分 / 历史观测','Planning score / historical evidence'),tr('预计费用','Est. cost')].join(' | ')+' |',
          '| --- | --- | --- | --- | ---: |',
          ...evidence.map(row=>'| '+[row.subtaskId,row.model_id,row.is_selected?tr('已采用','Selected'):tr('备选','Alternative'),historicalMetricText(row,language)||tr('暂无可比观测','No comparable observations'),displayCost(row.estimated_cost_usd,row)].map(safe).join(' | ')+' |'),'');
      }
    }
    parts.push('');
  }
  let index=0;
  for(const route of routes.values()){
    const steps=route.steps||[],edges=steps.flatMap(step=>(step.depends_on||[]).map(dep=>dep+' -> '+step.subtask_id));
    parts.push(`#### ${tr('路线','Route')} ${++index} · ${route.plan_type==='split'?'Split':'Direct'}`,'',
      '| '+[tr('任务','Task'),tr('模型','Model'),tr('任务内容','Task details'),tr('依赖','Dependencies'),tr('预计输入 Token','Est. input tokens'),tr('预计输出 Token','Est. output tokens'),tr('预计费用','Est. cost')].join(' | ')+' |',
      '| --- | --- | --- | --- | ---: | ---: | ---: |',
      ...steps.map(step=>'| '+[step.subtask_id,step.model_id,step.function||step.instruction,(step.depends_on||[]).join(', ')||tr('无','None'),step.input_tokens_est??'?',step.output_tokens_est??'?',displayCost(step.estimated_step_cost_usd??step.base_task_cost_est_usd,route)].map(safe).join(' | ')+' |'),'',
      '**DAG**','', '```text',...steps.map(step=>step.subtask_id+' ['+step.model_id+']'),
      ...(edges.length?edges:[tr('无前置依赖','No dependency edges')]),'```','');
  }
  return parts;
}

export function conversationReportMarkdown(report,language='zh') {
  exportLanguage=language;
  const en=language==='en',tr=(zh,english)=>en?english:zh;
  const roles=en?{user:'User',assistant:'Assistant',system:'System',tool:'Tool'}:{user:'用户',assistant:'助手',system:'系统',tool:'工具'};
  return ['# SmartToken · '+tr('对话报告','Conversation Report'),'',
    '> '+tr('保存完整对话及每轮分析的全部策略、结构与模型规划；所有 Token 和费用为预测值。','Full conversation and every turn’s strategies, structures and model plans. All token and cost figures are estimates.'),'',
    '- '+tr('生成时间','Created')+': '+formatDate(report.createdAt),'',
    '## '+tr('完整对话记录','Full Transcript'),'',
    ...(report.conversation_messages||[]).flatMap((message,index)=>[
      `### ${index+1}. ${roles[message.role]||message.role}${message.createdAt?' · '+formatDate(message.createdAt):''}`,'',message.content||'', '']),
    ...(report.conversation_turns||[]).flatMap((turn,index)=>[
      `## ${tr('分析轮次','Analysis Turn')} ${index+1}`,'',
      '- '+tr('关联消息','Message')+': '+turn.message_id,'',
      reportToMarkdown(turn.report,language).replace(/^# /gm,'### '), '',
      ...conversationRouteDetails(turn.report,language)]),
    '---','SmartToken · Quality first. Token smart.',''].join('\n');
}

export function reportToMarkdown(report,language=getLanguage()) {
  exportLanguage=language;report=materialDisplayCopy(report);
  if(isConversationReport(report))return conversationReportMarkdown(report,language);
  if(report.report_purpose==='final_plan')return finalPlanMarkdown(report,language);
  if(report.materials)return reportToMarkdown({...report,materials:null},language)+'\n'+materialMarkdown(report.materials,language).join('\n');
  if(language==='en')return ['smarttoken_run','analysis_preview'].includes(report.type)?formalReportEnglish(report):genericReportEnglish(report);
  if(['smarttoken_run','analysis_preview'].includes(report.type))return formalReportMarkdown(report);
  const r = report;
  const m = r.metrics || {};
  const savings = metricPercent(r);
  const isSample = r.source === 'example';
  const quality = (typeof m.baselineQuality === 'number' && typeof m.optimizedQuality === 'number')
    ? `${m.baselineQuality} → ${m.optimizedQuality}（${m.qualityUnit || '5 分制'}）`
    : '待接入后台质量评分';
  return [
    `# ${r.title}`,
    '',
    '> SmartToken · Optimization Report',
    '',
    `- 报告编号：${r.id}`,
    `- 生成时间：${formatDate(r.createdAt)}`,
    `- 关联场景：${r.scenario || '通用对话'}`,
    `- 数据状态：${isSample ? '演示样例数据（非真实测量）' : r.source === 'backend' ? '后台返回' : '对话演示生成，实际指标待接入'}`,
    '',
    '## 一、执行摘要',
    '',
    r.summary || '—',
    '',
    '## 二、指标与质量约束',
    '',
    `| 指标 | 数值 |`,
    '| --- | --- |',
    `| 优化前 Token | ${formatNumber(m.baselineTokens)} |`,
    `| 优化后 Token | ${formatNumber(m.optimizedTokens)} |`,
    `| Token 消耗变化 | ${savings === null ? '待测量' : `${savings}% 减少`} |`,
    `| 质量评分变化 | ${quality} |`,
    `| 评估样本量 | ${formatNumber(m.evaluatedSamples)} |`,
    '',
    '## 三、关键发现',
    '',
    ...(r.findings || []).map(f => `- ${f}`),
    '',
    '## 四、优化建议与实施步骤',
    '',
    ...(r.recommendations || []).flatMap((rec,i) => [
      `### ${i+1}. [${rec.priority || 'P2'}] ${rec.title}`,
      '',
      rec.reason || '',
      '',
      '**实施动作**',
      ...(rec.steps || []).map((s,j) => `${j+1}. ${s}`),
      '',
      `**验证方式：** ${rec.validation || '按照实际业务目标验证'}`,
      ''
    ]),
    '## 五、阶段性行动计划',
    '',
    ...(r.roadmap || []).map(s => `- **${s.label || ''} · ${s.title}**：${s.detail || ''}`),
    '',
    '## 六、方法与数据说明',
    '',
    r.methodology || '基于对话与后台分析生成；具体数值以可追溯的真实数据为准。',
    '',
    ...analysisAppendix(r),
    ...smarttokenSections(r),
    '---',
    '',
    '© SmartToken · Quality first. Token smart.',
    ''
  ].join('\n');
}
export function downloadMarkdown(report,language=getLanguage()) {
  return downloadBlob(
    new Blob(['\uFEFF', reportToMarkdown(report,language)], {type:'text/markdown;charset=utf-8'}),
    makeReportFilename(report, 'md').replace(/\.md$/i,(language==='en'?'_EN':'')+'.md')
  );
}
