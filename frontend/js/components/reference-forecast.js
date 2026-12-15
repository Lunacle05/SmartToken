import {escapeHtml as e} from '../core/utils.js';

const warningText={
  QUALITY_EVIDENCE_INCOMPLETE:'当前任务的质量证据或门槛尚不完整，Token 预测不保证回答质量。',
  TASK_PLAN_REQUIRES_REVIEW:'任务拆分或分类仍待复核；本表按完整任务直接完成估算。',
  MATERIAL_REQUIRES_REVIEW:'部分材料内容仍待复核，未提取内容未计入预测。',
  MATERIAL_EMPTY_TEXT:'此材料未提取到可用文字，其内容未计入预测。请补充可读取的文本。',
  TASK_DOMAIN_NOT_CALIBRATED:'此类任务缺少历史校准依据，展示原始预测，不提供误差区间。',
  INPUT_TOKENS_APPROXIMATE:'输入 Token 为近似估算，实际用量取决于模型分词方式。',
  REFERENCE_MODELS_NOT_EXECUTABLE:'这些模型用于历史预测比较，本页不会调用它们执行任务。',
  MULTIMODAL_TEXT_ONLY_REFERENCE:'仅评估已提取文字；图表、版式和视觉理解尚未验证。',
  TOOLS_NOT_EXECUTED:'未执行外部工具，工具运行及其结果的用量尚未验证。',
  PDF_NON_TEXT_CONTENT_UNVERIFIED:'PDF 中的图像、版式或其他非文本内容仍待复核。',
  PDF_ANNOTATIONS_UNVERIFIED:'PDF 批注内容尚未验证。',
  PDF_PAGE_WITHOUT_TEXT:'部分 PDF 页面未提取到文字，未读取内容不计入预测。',
  MATERIAL_MIME_MISMATCH:'文件类型声明与内容识别结果不同，请核对上传文件。',
  DOCX_NON_TEXT_CONTENT_UNVERIFIED:'文档中的图片和其他非文本内容仍待复核。',
  DOCX_FIELDS_OR_REVISIONS_UNVERIFIED:'文档中的动态字段或修订尚未验证。',
  DOCX_EQUATION_LAYOUT_UNVERIFIED:'文档公式及其版式尚未验证。',
  XLSX_FORMULA_CACHE_UNVERIFIED:'表格公式未重新计算，现有缓存结果仍待复核。',
  XLSX_FORMULA_CACHE_MISSING:'部分表格公式缺少缓存结果，无法确定其计算值。',
  XLSX_FORMATTED_VALUES_UNVERIFIED:'表格显示格式与实际值的对应关系仍待复核。',
  XLSX_ERROR_CELL_PRESENT:'表格包含错误单元格，请检查原文件。',
  XLSX_NON_TEXT_CONTENT_UNVERIFIED:'表格中的图表、图片或其他非文本内容仍待复核。',
  OCR_TEXT_UNVERIFIED:'文字识别结果尚未经人工核对，可能存在漏字或误识别。',
  OCR_REQUEST_BUDGET_EXCEEDED:'本次文字识别时间预算已用尽，仅将已提取内容计入预测。剩余材料请拆分上传或补充文字。',
  OCR_LANGUAGE_ENGLISH_ONLY:'文字识别仅覆盖英语，其他语言内容可能遗漏。',
  OCR_LANGUAGE_COVERAGE_UNVERIFIED:'文字识别对材料中各语言的覆盖程度尚未验证。',
  IMAGE_VISUAL_UNDERSTANDING_UNVERIFIED:'图片仅提取文字，图表和视觉含义尚未验证。',
  PDF_VISUAL_LAYOUT_UNVERIFIED:'扫描 PDF 的图表、公式和版式尚未验证。',
  PDF_OCR_UNAVAILABLE:'部分扫描页面暂时无法进行文字识别。',
  PDF_OCR_TIMEOUT:'部分扫描页面的文字识别超时。',
  PDF_OCR_PAGE_LIMIT:'扫描页面数量超过文字识别上限，剩余页面未读取。',
  PDF_OCR_PIXEL_LIMIT:'部分扫描页面尺寸超过文字识别限制。',
  PDF_OCR_FAILED:'部分扫描页面文字识别失败。'
};
const calibrationReasons={
  task_domain_not_calibrated:'任务类型缺少历史校准依据',
  plan_requires_review:'任务计划仍待复核',
  materials_present:'含上传材料，历史校准尚未覆盖',
  input_out_of_range:'输入超出历史校准范围',
  historical_bias_adjustment:'已应用历史偏差校正',
  historical_reference_applied:'已应用历史偏差校正',
  not_configured:'尚未配置历史校准数据',
  invalid_artifact:'历史校准数据无效或不可用',
  scope_mismatch:'与历史校准适用范围不匹配',
  dependencies_present:'包含上游依赖，历史校准尚未覆盖',
  unsupported_task_type:'历史校准不支持此任务结构',
  template_mismatch:'预测模板与历史校准不匹配',
  predictor_mismatch:'预测器版本与历史校准不匹配',
  unknown_model:'该模型不在历史校准记录中',
  insufficient_groups:'可用历史样本不足',
  invalid_input_chars:'输入长度信息无效',
  invalid_raw_prediction:'原始预测无效',
  calibration_unavailable:'暂无适用的历史校准数据',
  model_not_calibrated:'该模型暂无适用的历史校准数据'
};
const qualityReasons={QUALITY_UNKNOWN:'能力评分、来源或门槛不完整',QUALITY_BELOW_MINIMUM:'未满足配置的质量门槛',
  QUALITY_BELOW_THRESHOLD:'未满足配置的质量门槛',QUALITY_RULE_FAILED:'未满足配置的质量门槛',
  PLAN_REQUIRES_REVIEW:'任务计划仍待复核',TASK_PLAN_REQUIRES_REVIEW:'任务计划仍待复核',
  TASK_DIMENSIONS_UNKNOWN:'任务类型尚未确认',MATERIAL_REQUIRES_REVIEW:'材料内容仍待复核',
  UNAVAILABLE:'该参考模型不可执行',UNSUPPORTED_MODALITY:'所需的多模态能力尚未验证',
  UNSUPPORTED_TOOLS:'所需工具能力尚未验证'};
const sourceHosts=new Set(['huggingface.co','github.com','raw.githubusercontent.com','arxiv.org','openreview.net',
  'ai.google.dev','storage.googleapis.com','research.google','deepmind.google','ai.meta.com','www.llama.com','llama.com',
  'qwenlm.github.io','qwen.ai','www.deepseek.com','deepseek.com','api-docs.deepseek.com','nousresearch.com','www.nousresearch.com']);
const number=value=>typeof value==='number'&&Number.isFinite(value)?e(value):'—';
const money=value=>typeof value==='number'&&Number.isFinite(value)?`$${value.toFixed(8)}`:'—';

export const forecastWarningText=code=>warningText[code]||String(code);

function sourceLink(value){
  if(typeof value!=='string'||!/^https?:\/\//i.test(value)||/[\u0000-\u0020\u007f]/.test(value))return '';
  try{
    const url=new URL(value);
    if(!['http:','https:'].includes(url.protocol)||url.username||url.password||url.port||!sourceHosts.has(url.hostname))return '';
    return `<a class="forecast-source" href="${e(url.href)}" target="_blank" rel="noopener noreferrer">${e(url.hostname)} · 查看原始来源</a>`;
  }catch{return '';}
}

function calibrationDetails(row){
  const c=row.calibration;
  if(!c)return '<p>历史校准：未提供；请按原始预测参考。</p>';
  const reason=calibrationReasons[c.reason]||c.reason||'未提供原因';
  const interval=c.applied&&c.interval;
  return `<p>历史校准：${c.applied?'已应用历史偏差校正':'未应用校正'} · ${e(reason)}</p>`+
    (interval&&Number.isFinite(interval.lower)&&Number.isFinite(interval.upper)?
      `<p>历史误差参考 ${number(interval.lower)}–${number(interval.upper)} Token${Number.isFinite(interval.nominal_coverage)?` · 名义 ${number(Math.round(interval.nominal_coverage*100))}%`:''}；不保证本次覆盖率。</p>`:'');
}

function evidenceDetails(row){
  const evidence=(Array.isArray(row.quality_evidence)?row.quality_evidence:[]).filter(q=>
    q&&q.model_id===row.model_id&&typeof q.score==='number'&&Number.isFinite(q.score)&&q.score>=0&&
    typeof q.scale_max==='number'&&Number.isFinite(q.scale_max)&&q.scale_max>0&&q.score<=q.scale_max);
  const quality=row.strict_quality_eligible===true?'满足已配置的质量门槛；本次回答质量仍未验证':
    '尚未通过质量门槛'+(row.strict_quality_reason?'：'+(qualityReasons[row.strict_quality_reason]||row.strict_quality_reason):'');
  return `<details class="forecast-details"><summary>校准与质量依据${evidence.length?` · ${e(evidence.length)} 项`:''}</summary>
    ${calibrationDetails(row)}<p>${e(quality)}</p>
    ${evidence.length?'<p>以下为此模型的公开测评参考，保留原始量表和测试设置，不代表本次任务的准确率。</p>':'<p>暂无与此模型及任务匹配的公开质量证据。</p>'}
    ${evidence.map(q=>`<div class="forecast-evidence"><strong>${e(q.benchmark)} · ${number(q.score)} / ${number(q.scale_max)}</strong>
      <p>指标：${e(q.metric||'见原始来源')} · 设置：${e(q.setting)}</p>
      <p>${sourceLink(q.source_url)||'来源链接未通过校验；原始记录可在响应详情中查看。'}</p>
      <p>来源版本：${e(q.source_revision)} · 收录日期：${e(q.retrieved_on)}</p>
      ${q.source_locator?`<p>来源位置：${e(q.source_locator)}</p>`:''}
      <p>比较组：${e(q.comparability_group)} · 仅作公开参考</p></div>`).join('')}
    </details>`;
}

function limits(row){
  const reservation=typeof row.context_tokens_reserved==='number'&&Number.isFinite(row.context_tokens_reserved)&&row.context_tokens_reserved>=0;
  return `<span class="forecast-limit ${row.within_budget===false?'is-warning':''}">${row.within_budget===true?'预算内':row.within_budget===false?'超出预算':'预算状态未知'}</span>
    <span class="forecast-limit ${row.within_context_window===false?'is-warning':''}">${row.within_context_window===true?'上下文窗口内':row.within_context_window===false?'超出上下文窗口':'上下文状态未知'}</span>
    ${reservation?`<small title="按预计输入，加上预计输出与请求输出上限中较大的值预留。">上下文预留 ${number(row.context_tokens_reserved)} Token</small>`:''}
    <span class="forecast-limit ${row.output_cap_risk===true?'is-warning':''}">${row.output_cap_risk===true?'超过输出上限':row.output_cap_risk===false?'输出上限内':'输出上限状态未知'}</span>`;
}

export function hasReferenceForecast(view){
  return ['ready','partial'].includes(view.forecast?.status)&&Array.isArray(view.forecast?.rows)&&view.forecast.rows.length>0;
}

export function renderReferenceForecast(forecast){
  if(!forecast)return '';
  const ready=hasReferenceForecast({forecast});
  const warnings=Array.isArray(forecast.warnings)?forecast.warnings:[];
  if(!ready)return `<section class="forecast-results"><h3>暂无可用的 Token 预测</h3>${warnings.map(w=>`<p class="pipeline-note">${e(forecastWarningText(w))}</p>`).join('')}</section>`;
  const partial=forecast.status==='partial';
  const domain=forecast.domain_status==='historical_task_family'?'任务类型属于历史编程 / 数学范围；历史误差不保证本次覆盖。':
    forecast.domain_status==='unvalidated_task_family'?'此任务类型尚未验证预测误差。':'任务类型的历史覆盖情况未确认。';
  return `<section class="forecast-results" aria-labelledby="forecast-title">
    <div class="forecast-heading"><div><h3 id="forecast-title">Token 预测结果</h3>
      <p>${forecast.scope==='prompt_and_extracted_materials'?'任务与已提取材料文本':'完整任务文本'} · 直接完成参考 · ${e(forecast.rows.length)} 个模型</p></div>
      <span class="forecast-status${partial?' is-partial':''}">预测已完成${partial?' · 部分内容待复核':''}</span></div>
    <p class="forecast-description">${e(domain)}${forecast.plan_basis==='direct_reference_pending_review'?' 本表按全文直接完成估算，任务规划仍待复核。':''}预测不保证回答质量，也不代表模型已执行。</p>
    ${warnings.length?`<ul class="forecast-warnings">${warnings.map(w=>`<li>${e(forecastWarningText(w))}</li>`).join('')}</ul>`:''}
    <div class="forecast-table-wrap" tabindex="0" role="region" aria-label="各模型 Token 预测，可横向滚动">
      <table class="forecast-table"><thead><tr><th scope="col">参考模型</th><th scope="col">预计输入</th><th scope="col">DL 原始输出</th>
        <th scope="col">预计输出</th><th scope="col">预计总 Token</th><th scope="col">预计费用 USD</th><th scope="col">约束检查</th><th scope="col">预测与质量依据</th></tr></thead>
      <tbody>${forecast.rows.map(row=>`<tr class="forecast-model-row"><th scope="row">${e(row.model_id)}</th>
        <td>${number(row.input_tokens_est)}</td><td>${number(row.raw_output_tokens_est)}</td>
        <td>${number(row.output_tokens_est)}<small>${row.calibration?.applied?'已校正':'未校正'}</small></td>
        <td class="forecast-total">${number(row.estimated_total_tokens)}</td><td>${money(row.estimated_cost_usd)}</td>
        <td>${limits(row)}</td><td>${evidenceDetails(row)}</td></tr>`).join('')}</tbody></table></div>
    <p class="forecast-description">预计总 Token 为输入与输出之和，不按输出上限截断。${forecast.rows.some(row=>Number.isFinite(row.context_tokens_reserved))?'上下文检查按预计输入，加上预计输出与请求输出上限中较大的值预留。':''}实际 Token 未知。</p>
    </section>`;
}
