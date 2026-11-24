/**
 * Markdown report serializer.
 * The same structured report object is used by the UI and by both exporters.
 */
import { formatDate, formatNumber, metricPercent, makeReportFilename } from '../core/utils.js';
import { downloadBlob } from './download.js';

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
export function reportToMarkdown(report) {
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
    '> SmartSpace · Optimization Report',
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
    '---',
    '',
    '© SmartSpace · Quality first. Token smart.',
    ''
  ].join('\n');
}
export function downloadMarkdown(report) {
  downloadBlob(
    new Blob(['\uFEFF', reportToMarkdown(report)], {type:'text/markdown;charset=utf-8'}),
    makeReportFilename(report, 'md')
  );
}
