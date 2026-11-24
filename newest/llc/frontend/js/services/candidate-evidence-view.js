/** Human-readable task-focused comparisons. Keep raw evidence auditable, never calibrate implicitly. */
import {escapeHtml} from '../core/utils.js';

export const capabilityNames=Object.freeze({
  agents:'智能体',coding:'编程',reasoning:'推理',knowledge:'知识应用',
  math:'数学',multilingual:'多语言',multimodal:'多模态',
  instruction_following:'指令遵循'
});

const approvedHosts=new Set([
  'anthropic.com','www.anthropic.com','platform.claude.com',
  'api-docs.deepseek.com','deepseek.com','www.deepseek.com',
  'help.aliyun.com','qwenlm.github.io','livebench.ai','www.livebench.ai',
  'assets.claude.com','epoch.ai','www.epoch.ai'
]);

export function primarySourceUrl(raw) {
  try {
    const u=new URL(String(raw||''));
    return u.protocol==='https:'&&approvedHosts.has(u.hostname)?u.href:null;
  } catch(_) {return null;}
}

export const dimensionName=(dim)=>capabilityNames[dim]||String(dim||'未标注能力');
const evidenceSummary=Object.freeze({
  documented_capability_without_comparable_score:'官网介绍了相关能力，暂无可比测试分',
  older_version_only_no_current_score:'仅旧版本有测试记录，不套用到当前版本',
  not_published_for_exact_version:'暂未找到该版本的公开测试分',
  officially_unsupported_capability:'官方明确不支持该能力',
  no_provider_evidence_loaded:'尚无对应的官方测试记录'
});

export function evidenceStatusText(status){return evidenceSummary[status]||'暂无可核验的对应版本资料';}

export function candidateStatusText(status) {
  return ({qualified:'符合已核验门槛',provisional:'质量仍需验证',
    excluded:'不满足必要条件',unscored:'未设置质量门槛'})[status]||'评估中';
}

function metricValue(metric) {
  const score=typeof metric?.value==='number'&&Number.isFinite(metric.value)?metric.value:null;
  if(score===null)return '数值未核实';
  if(metric.unit==='percent')return `${score}%`;
  if(metric.unit==='benchmark_points')return `${score} 分`;
  return `${score} ${metric.unit||''}`.trim();
}

function benchmarkRows(info) {
  const items=Array.isArray(info?.benchmarks)?info.benchmarks:[];
  if(!items.length){
    const txt=evidenceSummary[info?.status]||'尚无对应官方测试资料';
    const claim=primarySourceUrl(info?.claim_source_url);
    return {
      main:`<span class="capability-not-measured">${escapeHtml(txt)}</span>`,
      sources:claim?`<a href="${escapeHtml(claim)}" target="_blank" rel="noopener noreferrer">官方能力说明</a>`:'未找到可核验的同版本链接'
    };
  }
  return {
    main:items.map(m=>`<span class="capability-metric">${escapeHtml(m.benchmark||'官方测试')} <strong>${escapeHtml(metricValue(m))}</strong></span>`).join(''),
    sources:items.map(m=>{
      const url=primarySourceUrl(m.source_url);
      const name=escapeHtml(m.benchmark||'官方测试');
      const detail=escapeHtml(m.evaluation_notes||'请核对原始测试条件和版本');
      return `<div>${url?`<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${name} · 查看官网</a>`:name}<small>${detail}</small></div>`;
    }).join('')
  };
}

/** Show only 3 task-focused choices; the selected route model is always first.
 * The backend has already checked remaining whole-route budget. Legacy reports
 * can be rendered locally, but do not pretend an excluded model is viable.
 */
export function topThreeCandidateRows(rows,{selectedModelId=null,preference='balanced'}={}) {
  if(!Array.isArray(rows))return [];
  const valid=rows.filter(r=>r&&r.planning_status!=='excluded'&&typeof r.model_id==='string');
  const selected=valid.find(r=>r.model_id===selectedModelId)||null;
  const alternatives=valid.filter(r=>r.model_id!==selectedModelId);
  // Backend shortlists preserve their vetted order; legacy full audits get a
  // deterministic fallback. Never assign numeric scores to missing quality.
  const backendRanked=alternatives.every(r=>Number.isInteger(r.rank)&&r.rank>0);
  if(backendRanked){
    alternatives.sort((a,b)=>a.rank-b.rank || a.model_id.localeCompare(b.model_id));
  }else{
    const tier=r=>r.planning_status==='qualified'?2:Number.isFinite(r.independent_benchmark_mean)?1:0;
    const cost=r=>Number.isFinite(r.estimated_cost_usd)?r.estimated_cost_usd:Infinity;
    const utility=r=>{
      const q=Number.isFinite(r.independent_benchmark_mean)?r.independent_benchmark_mean:null;
      return q===null?-Infinity:q/Math.max(cost(r),1e-12);
    };
    alternatives.sort((a,b)=>{
      if(preference==='quality_first')return tier(b)-tier(a)
        || (Number(b.independent_benchmark_mean)||-1)-(Number(a.independent_benchmark_mean)||-1)
        || cost(a)-cost(b) || a.model_id.localeCompare(b.model_id);
      if(preference==='balanced')return tier(b)-tier(a) || utility(b)-utility(a)
        || cost(a)-cost(b) || a.model_id.localeCompare(b.model_id);
      return (a.planning_status==='qualified'?0:1)-(b.planning_status==='qualified'?0:1)
        || cost(a)-cost(b) || a.model_id.localeCompare(b.model_id);
    });
  }
  return [...(selected?[selected]:[]),...alternatives].slice(0,3);
}

function dimensionHtml(row,dim) {
  const official=row?.official_raw_evidence_by_dimension?.[dim];
  const comparable=row?.known_comparable_historical_scores?.[dim];
  const hasComparable=typeof comparable==='number'&&Number.isFinite(comparable);
  const metric=benchmarkRows(official);
  const epochMetrics=Array.isArray(row?.epoch_source_native_evidence_by_dimension?.[dim])
    ?row.epoch_source_native_evidence_by_dimension[dim]:[];
  const epochHtml=epochMetrics.map(m=>`<span class="capability-independent">Epoch AI 原始测评：${escapeHtml(m.benchmark||'测试')} <strong>${escapeHtml(metricValue(m))}</strong></span>`).join('');
  const independent=row?.independent_benchmark_scores?.[dim];
  const independentHtml=Number.isFinite(independent)
    ?`<span class="capability-independent">LiveBench 同版分项 <strong>${escapeHtml(Number(independent).toFixed(1))}/100</strong></span>`:'';
  return `<div class="capability-dimension">
    <span class="capability-name">${escapeHtml(dimensionName(dim))}</span>
    <div>${hasComparable?`<span class="capability-calibrated"><strong>${escapeHtml(comparable)}/100</strong> 历史同口径评分</span>`:''}${independentHtml}${epochHtml}${metric.main}</div>
  </div>`;
}

function evidenceDetails(row,dims) {
  const items=dims.map(dim=>{
    const info=row?.official_raw_evidence_by_dimension?.[dim];
    const result=benchmarkRows(info);
    return `<div class="capability-origin"><strong>${escapeHtml(dimensionName(dim))}</strong>${result.sources}</div>`;
  });
  const independentUrl=primarySourceUrl(row?.independent_benchmark_source_url);
  const independentScores=row?.independent_benchmark_scores||{};
  const independentNote=Object.keys(independentScores).length
    ?`<div class="capability-origin"><strong>独立评测 · LiveBench v1 (2026-06-25)</strong>${independentUrl?`<a href="${escapeHtml(independentUrl)}" target="_blank" rel="noopener noreferrer">查看评测方原始榜单</a>`:''}<small>模型配置：${escapeHtml(row?.independent_evaluated_label||'需要核验')}；仅同版本分项排名，不构成质量达标认证。</small></div>`:'';
  const epochFacts=dims.flatMap(dim=>Array.isArray(row?.epoch_source_native_evidence_by_dimension?.[dim])
    ?row.epoch_source_native_evidence_by_dimension[dim]:[]);
  const epochUrl=primarySourceUrl(row?.epoch_evidence_source_url);
  const epochNote=epochFacts.length
    ?`<div class="capability-origin"><strong>独立来源 · Epoch AI 公开模型成绩</strong>${epochUrl?`<a href="${escapeHtml(epochUrl)}" target="_blank" rel="noopener noreferrer">查看精确型号成绩</a>`:''}<small>原始百分比由不同基准构成，不能与 LiveBench 或 YJR 质量评分混算；部分成绩经公开表格四舍五入。</small></div>`:'';
  const pending=(row?.missing_quality_dimensions||[]).map(dimensionName);
  const failed=(row?.below_threshold_dimensions||[]).map(dimensionName);
  const history=Object.entries(row?.known_comparable_historical_scores||{}).map(([d,v])=>`${dimensionName(d)} ${v}/100`).join('；');
  const notes=[history?`已核验历史评分：${escapeHtml(history)}`:'暂无足够的同口径历史质量评分',
    pending.length?`尚需统一评测：${escapeHtml(pending.join('、'))}`:'',
    failed.length?`未达到配置门槛：${escapeHtml(failed.join('、'))}`:'',
    row?.model_lifecycle?.state==='deprecated_on_2026-09-30'?'该历史版本已进入弃用流程；实际部署前需要核实可用性。':''];
  return `<details class="capability-sources"><summary>查看评测依据与质量说明</summary>
    ${independentNote}${epochNote}${items.join('')}${notes.filter(Boolean).map(n=>`<p>${n}</p>`).join('')}
  </details>`;
}

function decisionText(row,isSelected) {
  const prefix=isSelected?'当前规划选用；':'';
  if(row.planning_status==='excluded')return `${prefix}未满足本任务的必要条件，不列为可行推荐。`;
  if(row.planning_status==='qualified')return `${prefix}已有同口径评分支持质量门槛判断，仍需与费用综合比较。`;
  if(row.planning_status==='provisional'){
    if(row.independent_benchmark_complete)
      return `${prefix}有完整同版独立分项成绩可供研究性比较，质量门槛仍待验证。`;
    if((row.independent_observed_count||0)>0)
      return `${prefix}仅部分任务相关维度有同版独立观测；未测能力仍未知，不代表本任务整体质量更高。`;
    return `${prefix}可作为规划候选，但所需能力的可比质量证据仍不足。`;
  }
  return `${prefix}可以查看能力资料和估算费用，但当前无法确认质量优势。`;
}

export function candidateEvidenceTableHtml(rows,{selectedModelId=null,preference='balanced',comparedModelCount=null,budgetVerified=false}={}) {
  if(!Array.isArray(rows)||!rows.length)return '<p class="route-note">暂无可比较的候选模型数据。</p>';
  const shortlist=topThreeCandidateRows(rows,{selectedModelId,preference});
  const taskDims=[...new Set(shortlist.flatMap(r=>Array.isArray(r.all_task_dimensions)?r.all_task_dimensions:[]))];
  const title=taskDims.length?taskDims.map(dimensionName).join('、'):'尚未标注任务能力';
  return `<div class="capability-comparison">
    <p class="capability-showing">只展示当前路线的 ${shortlist.length} 个优先候选${Number.isInteger(comparedModelCount)&&comparedModelCount>shortlist.length?`（候选池共 ${comparedModelCount} 个，完整数据保留后台审计）`:''}</p>
    <p class="capability-task-line"><strong>本任务重点能力：</strong>${escapeHtml(title)}。系统只比较当前任务涉及的维度，不要求每个子任务都使用全部八维。</p>
    <div class="capability-comparison-scroll"><table class="official-benchmark-table capability-table">
      <thead><tr><th>候选模型</th><th>相关能力表现</th><th>预计费用</th><th>比较结论</th></tr></thead><tbody>
      ${shortlist.map((row,i)=>{
        const dims=Array.isArray(row.all_task_dimensions)?[...new Set(row.all_task_dimensions)]:[];
        const chosen=!!selectedModelId&&row.model_id===selectedModelId;
        const cost=typeof row.estimated_cost_usd==='number'&&Number.isFinite(row.estimated_cost_usd)
          ?row.estimated_cost_usd:null;
        return `<tr class="${chosen?'capability-selected':''}">
          <td><strong>${escapeHtml(row.model_id||'未知模型')}</strong><small class="capability-choice">${chosen?'✓ 当前路线采用':`备选 ${i}`}</small><small>${escapeHtml(candidateStatusText(row.planning_status))}</small></td>
          <td>${dims.length?dims.map(dim=>dimensionHtml(row,dim)).join(''):'<span class="capability-not-measured">本任务未标注能力维度</span>'}
             ${evidenceDetails(row,dims)}</td>
          <td><strong>${cost!==null&&cost>=0?'$'+cost.toFixed(8):'未提供'}</strong><small>${escapeHtml(row.price_date||'参考历史价格')}</small></td>
          <td class="capability-decision">${escapeHtml(decisionText(row,chosen))}</td>
        </tr>`;
      }).join('')}
      </tbody></table></div>
    <p class="capability-method-note">LiveBench 同版分项用于研究性比较；Epoch AI 与厂商官网的单项基准均保留原始测试尺度，不跨来源加权或冒充质量认证。前三名展示当前已选模型及最多两个备选（全路线预算可能改变单项排序）；${budgetVerified?'备选已按全路线预算核算。':'历史记录未提供逐备选的全路线预算复核。'}费用为 Token 代理预测，不是账单。</p>
  </div>`;
}
