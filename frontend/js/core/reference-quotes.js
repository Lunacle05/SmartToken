/* Model Evaluation historical reference analysis: capability -> quality -> price.
 * Only the real Optimization routes above are executable. Do not turn a price-only floor
 * or a partially rated model into a recommendation. */
import {escapeHtml} from './utils.js';
import {routeSignature} from './route-choice.js';
import {displayCost,displayPerMillion,currencyCode} from './cost-display.js';

const money = value => displayCost(value);
const e = value => escapeHtml(String(value??''));
const statuses={qualified:'质量证据达标',pending:'质量待核验',excluded:'未满足约束'};
const reasonNames={
  QUALITY_SNAPSHOT_HASH_MISMATCH:'评分来源校验不一致',
  QUALITY_SNAPSHOT_UNAVAILABLE:'评分来源未提供',
  QUALITY_POLICY_MISSING:'缺质量门槛配置',
  QUALITY_SOURCE_UNVERIFIED:'评分来源未核实',
  QUALITY_EVIDENCE_UNMATCHED:'模型评分与来源证据不一致',
  QUALITY_SNAPSHOT_INVALID:'质量快照数据无效',
  QUALITY_DIMENSION_UNSCORED:'未设能力评分维度',
  QUALITY_UNKNOWN:'缺少相关维度分数',
  QUALITY_BELOW_THRESHOLD:'已有分数低于门槛',
  TOOLS_UNSUPPORTED:'不支持工具调用',
  MODALITY_UNSUPPORTED:'不满足模态要求',
  CONTEXT_TOO_SMALL_PROXY:'参考上下文不足',
  TEXT_UNSUPPORTED:'不支持文本'
};

export function referenceQuotesHtml(preview, selectedRoute) {
  const items=Array.isArray(preview?.reference_quote_comparison)?preview.reference_quote_comparison:[];
  const signature=routeSignature(selectedRoute);
  const scenario=items.find(item=>item.executable_route_signature===signature);
  if(!scenario) return '';
  const quotes=Array.isArray(scenario.single_model_quotes)?scenario.single_model_quotes:[];
  const tasks=Array.isArray(scenario.task_quality_assessments)?scenario.task_quality_assessments:[];
  if(!quotes.length&&!tasks.length)return '';
  const ids=(selectedRoute?.steps||[]).map(s=>s.subtask_id);
  const qualityVerified=scenario.quality_source_integrity==='verified';
  const date=quotes.map(x=>x.price_date).filter(Boolean).sort().at(-1)||'unknown';
  const table=quotes.map(item=>`<tr><th scope="row">${e(item.model_id)}${item.price_exact_for_all_requests===false?' *':''}</th>
    <td>${e(statuses[item.quality_status]||'质量未知')}</td>
    <td>${displayPerMillion(item.input_usd_per_1m)} / ${displayPerMillion(item.output_usd_per_1m)}</td>
    ${ids.map(id=>`<td>${money(item.steps.find(s=>s.subtask_id===id)?.cost_est_usd)}</td>`).join('')}
    <td><strong>${money(item.total_est_usd)}</strong></td></tr>`).join('');
  const stepTable=tasks.map(t=>{
    const qualified=t.cheapest_qualified;
    const partial=(t.provisional_shortlist||[]).filter(x=>(x.scored_dimensions||[]).length);
    // If zero dimensions are scored by all candidates, no model should be
    // highlighted simply because its historical price is low.
    const message=qualified
      ? `质量证据达标候选 ${e(qualified.model_id)} · ${money(qualified.cost_est_usd)}`
      : partial.length
        ? `有部分历史维度评分：${partial.slice(0,2).map(a=>e(a.model_id)).join('、')}（待核验）`
        : '暂无可确认的质量匹配模型';
    return `<div class="reference-task-row"><span class="reference-task-id">${e(t.subtask_id)}</span>
      <span class="reference-task-dims">${(t.dimensions||[]).map(e).join('、')||'通用任务'}</span>
      <span class="reference-task-result">${message}</span></div>`;
  }).join('');
  const details=tasks.map(t=>`<div class="reference-task-audit"><strong>${e(t.subtask_id)} · ${(t.dimensions||[]).map(e).join('、')||'通用任务'}</strong>
    <div class="reference-prices-scroll"><table class="reference-prices-table"><thead><tr>
      <th>模型</th><th>证据状态</th><th>已有相关评分</th><th>待补充 / 排除原因</th></tr></thead><tbody>
      ${(t.candidates||[]).map(c=>`<tr><td>${e(c.model_id)}</td><td>${e(statuses[c.status]||c.status)}</td>
        <td>${Object.entries(c.recorded_quality_scores||{}).map(([d,s])=>`${e(d)} ${e(s)}`).join('；')||'—'}</td>
        <td>${e(reasonNames[c.reason]||c.reason)}${(c.missing_dimensions||[]).length?' · '+(c.missing_dimensions||[]).map(e).join('、'):''}</td></tr>`).join('')}
    </tbody></table></div></div>`).join('');
  return `<section class="reference-model-prices" aria-label="Model Evaluation 模型能力与费用参考">
    <div class="reference-prices-heading"><h3>Model Evaluation · 按任务能力筛选模型</h3>
      <span class="badge">${quotes.length} 个参考模型 · 尚不可执行</span></div>
    <div class="reference-task-matches">${stepTable}</div>
    <p class="reference-model-caption">${qualityVerified
      ? '模型先通过能力与质量门槛，再比较预测费用；此处仍属历史参考，并非执行结果。'
      : '当前质量评分来源尚未通过一致性校验，不能据此确定“均衡最优”或“质量最优”。'}</p>
    <details class="reference-prices-details"><summary>查看逐任务质量证据与历史报价</summary>
      ${details}
      ${quotes.length?`<div class="reference-prices-scroll"><table class="reference-prices-table"><thead><tr>
        <th>模型</th><th>质量状态</th><th>输入 / 输出 ${currencyCode()} · 百万 Token</th>
        ${ids.map(id=>`<th>${e(id)}</th>`).join('')}<th>总价</th></tr></thead><tbody>${table}</tbody></table></div>`:'<p class="reference-model-caption">当前没有模型满足整条路线的基础能力要求，无法形成可比较的整路报价。</p>'}
      <p class="reference-model-caption">Model Evaluation 历史报价截至 ${e(date)}；使用当前可执行路线的 Token 预测作为统一比较基准，不是对这些模型逐一预测。价格不含规划、合并及重试。</p>
      <p class="reference-model-caption">* 部分价格为区间上界。未核验质量或未接入 Provider 的模型不能进入执行路线。</p>
    </details>
  </section>`;
}
