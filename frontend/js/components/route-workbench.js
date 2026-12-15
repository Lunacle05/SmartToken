import {CONFIG} from '../config.js';
import {escapeHtml as e,makeId} from '../core/utils.js';
import {renderReferenceForecast,hasReferenceForecast,forecastWarningText} from './reference-forecast.js';

const names={coding:'编程',math:'数学',reasoning:'推理',knowledge:'知识',agents:'工具与智能体',
  multilingual:'多语言',multimodal:'多模态',instruction_following:'指令遵循（辅助）'};
const money=n=>typeof n==='number'&&Number.isFinite(n)?`$${n.toFixed(8)}`:'—';

export async function encodeAttachments(files) {
  const items=Array.from(files||[]);
  if(items.length>4)throw new Error('最多上传 4 个文件');
  let total=0;
  for(const file of items){
    if(!/\.(txt|md|csv|json|pdf|docx|xlsx|png|jpe?g)$/i.test(file.name))throw new Error('不支持该文件格式。请使用 TXT、MD、CSV、JSON、PDF、DOCX、XLSX、PNG 或 JPEG 文件。');
    if(!file.size)throw new Error('文件为空，请选择包含实际内容的文件后重新上传。');
    if(file.size>4*1024*1024)throw new Error('单个文件超过 4 MiB，请压缩或拆分后重新上传。');
    total+=file.size;
  }
  if(total>8*1024*1024)throw new Error('文件合计不能超过 8 MiB');
  return Promise.all(items.map(async file=>{
    const bytes=new Uint8Array(await file.arrayBuffer());
    if(bytes.length!==file.size)throw new Error('文件读取长度发生变化，请重新上传');
    let binary='';
    for(let offset=0;offset<bytes.length;offset+=32768)binary+=String.fromCharCode(...bytes.subarray(offset,offset+32768));
    return {name:file.name,content_base64:btoa(binary),...(file.type?{mime_type:file.type}:{})};
  }));
}

function calibrationSummary(step){
  const c=step.calibration;
  if(!c)return '';
  const interval=c.interval;
  const reason=c.reason==='input_out_of_range'?'输入超出历史校准范围':c.reason;
  return `<p class="pipeline-footnote">DL 原预测 ${e(step.raw_output_tokens_est)} · ${c.applied?'已应用历史偏差校正':'未应用校正：'+e(reason)}</p>`+
    (interval?`<p class="pipeline-note">历史误差参考 ${e(interval.lower)}–${e(interval.upper)} Token · 名义 ${e(Math.round(interval.nominal_coverage*100))}% · 不保证本次覆盖率</p>`:'');
}

function materialSummary(materials){
  if(!materials?.sources?.length)return '';
  return `<details><summary>材料解析来源 · ${e(materials.sources.length)} 个文件 · ${e(materials.sources.map(s=>s.name).join('、'))}</summary>
    ${materials.sources.map(s=>`<p class="pipeline-footnote"><strong>${e(s.name)}</strong> · ${e(s.extraction_method)}${s.ocr_languages?' · OCR '+e(s.ocr_languages):''}<br/>SHA-256 ${e(s.sha256)}<br/>${e((s.references||[]).map(r=>r.ref||JSON.stringify(r)).join('、'))}</p>`).join('')}
    <p class="pipeline-note">${materials.requires_review?'材料含未验证内容，需要复核。':'已将提取文本计入预测输入。'}图像 OCR 只提取文字，不代表已验证图表或视觉理解。</p>
    ${(materials.warnings||[]).map(w=>`<p class="pipeline-footnote">${e(forecastWarningText(w))}</p>`).join('')}</details>`;
}

function planningSummary(view){
  const audit=view.planning_audit;
  if(!audit)return '';
  const explanations={
    split_without_candidate_boundary:'模型倾向拆分，但未找到可靠的拆分边界。可补充明确步骤；若任务适合整体完成，可取消“允许拆分比较”后重试。',
    uncertain_labels:'部分任务标签分数接近判定门槛，请明确任务类型、所需材料和输出要求。'
  };
  const tasks=[view.task_plan?.direct_task,...(view.task_plan?.subtasks||[])].filter(Boolean);
  return `<section class="pipeline-alert"><div><strong>ML 任务分析 · ${audit.status==='ok'?'已通过规划检查':'需要复核'}</strong>
    ${tasks.map(task=>`<p>${e(task.subtask_id)}：${(task.dimensions||[]).map(d=>{
      const score=task.dimension_confidence?.[d];
      return e(names[d]||d)+(typeof score==='number'?`（标签分数 ${e(score.toFixed(3))}）`:'');
    }).join('、')}</p>`).join('')}
    ${tasks.length?'<p>标签分数是分类模型输出，不代表答案准确率。</p>':''}
    ${(audit.reasons||[]).map(reason=>`<p>${e(explanations[reason]||reason)}</p>`).join('')}
    ${audit.status!=='ok'?(hasReferenceForecast(view)?'<p>已完成全文直接预测；任务规划尚未通过，严格推荐仍需复核。</p>':'<p>规划检查尚未通过，尚未进行 DL Token 预测。</p>'):''}
    </div></section>`;
}

function qualitySummary(route,tokenObjective) {
  if(typeof route.estimated_quality!=='number')return '';
  const ratio=tokenObjective?route.quality_per_token:route.quality_per_usd;
  const status=tokenObjective?route.token_efficiency_status:route.efficiency_status;
  const efficiency=status==='zero_cost_positive_quality'?'零增量费用，按质量排序':
    typeof ratio==='number'&&Number.isFinite(ratio)?(tokenObjective?(ratio*1000).toFixed(4)+' / 千 Token':ratio.toFixed(2)+' / USD'):'未定义';
  return '<p>历史质量代理 '+e((route.estimated_quality*100).toFixed(2))+'%</p><p class="pipeline-footnote">性价比：'+e(efficiency)+'</p>';
}

export function renderRoutesHtml(view) {
  const forecast=view.data_mode==='recommendation_forecast';
  const routes=view.recommendations?view.recommendations.map((r,i)=>r.route?{...r.route,rank:i+1,label:r.label,preference:r.preference,same_as:r.same_as,historical_outcome:r.historical_outcome}:null):(view.routes||[]);
  const cards=(forecast?routes.filter(Boolean):routes).map((route,i)=>route?`<article class="route-card">
    <div class="subtask-head"><strong>路径 ${e(route.rank)} · ${e(route.label)}</strong>
      <span class="badge">${route.plan_type==='direct'?'Direct · 直接完成':'Split · 分步完成'}</span></div>
    <p class="route-cost">完整预计费用 ${money(route.estimated_total_cost_usd)}</p>
    ${typeof route.estimated_total_tokens==='number'?`<p class="route-cost">完整预计 Token ${e(route.estimated_total_tokens)}</p>`:''}
    ${qualitySummary(route,view.objective==='total_tokens')}
    ${route.output_cap_risk?'<p class="pipeline-note">预计输出超过设置上限，方案需要复核。</p>':''}
    ${route.same_as?`<p class="pipeline-note">与 ${e({cost_first:view.objective==='total_tokens'?'节省 Token 推荐':'省钱推荐',balanced:'均衡推荐',quality_first:'质量推荐'}[route.same_as])} 选中同一路径</p>`:''}
    ${route.historical_outcome?`<p class="pipeline-footnote">选路后查得原记录：得分 ${e(route.historical_outcome.score)}，历史记录费用 ${money(route.historical_outcome.cost)}；原生成设置。</p>`:''}
    <p class="pipeline-footnote">其中规划 / 汇总 / 上下文 / 重试：${money(route.overhead_cost_est_usd)}</p>
    <ol class="route-steps">${route.steps.map(step=>`<li>
      <strong>${e(step.subtask_id)} · ${e(step.model_id)}</strong>
      <div class="dimensions">${step.dimensions.length?step.dimensions.map(d=>`<span class="dimension">${e(names[d]||d)}</span>`).join(''):'<span class="dimension">General / Chit-chat · 未进行维度质量评分</span>'}</div>
      <p class="route-function">${e(step.function)}</p>
      <p class="pipeline-footnote">依赖：${e(step.depends_on.join('、')||'无')} · ${e(step.provider)}</p>
      <p class="pipeline-footnote">预计输入 ${e(step.input_tokens_est)} / 输出 ${e(step.output_tokens_est)} Token</p>
      ${calibrationSummary(step)}
      <p class="pipeline-footnote">本步基础费用 ${money(step.base_task_cost_est_usd)} · 上下文 ${money(step.context_cost_est_usd)}</p>
      <details><summary>历史能力依据</summary>${step.quality_evidence.map(q=>`<p class="pipeline-footnote">${e(names[q.dimension]||q.dimension)}：${q.score===null?'暂无':e(q.score)} · ${q.used_for_routing===false?'仅展示，不参与候选淘汰或质量排序':'门槛 '+(q.minimum===null?'未配置':e(q.minimum))}<br/>来源：${e(q.source||'暂无')}</p>`).join('')}</details>
    </li>`).join('')}</ol>
    ${(route.auxiliary_calls||[]).map(call=>`<p class="pipeline-footnote">${call.role==='planner'?'规划':'汇总'}模型：${e(call.model_id)} · 单次预计费用 ${money(call.cost_est_usd)}</p>`).join('')}
    <p class="pipeline-note">${route.quality_evidence_status==='estimated'?'规划分已补齐（含估计）':route.quality_evidence_status==='configured'?'已满足配置的能力门槛':'能力证据或门槛未齐全'} · 本次回答正确性待验证</p>
  </article>`:`<article class="route-card"><strong>${e(view.recommendations[i].label)}</strong><p>当前约束下无可行方案</p></article>`).join('');
  const offline=view.data_mode?.startsWith('offline');
  const modeLabel=forecast?'执行前方案推荐 · 历史参考模型 '+view.reference_model_count+' 个':
    offline?(view.data_mode==='offline_simulation'?'离线 Split 模拟':'历史数据离线选路')+' · 零 API 调用 · 参考模型 '+view.offline_model_count+' 个':
    (view.data_mode==='mock'?'Mock 联调数据 · ':'')+'可调用模型 '+view.callable_model_count+' 个';
  return `${renderReferenceForecast(view.forecast)}<section class="strict-routes">
    ${view.forecast?'<h3>通过质量门槛的推荐方案</h3><p class="pipeline-note">此处只展示满足当前规划与质量约束的路径；公开测评分数不会自动替代质量门槛。</p>':''}
    <p class="pipeline-note">${e(modeLabel)} · 可行路径 ${e(view.routes?.length||0)} / 3${view.missing_routes?` · 缺少 ${e(view.missing_routes)} 条`:''}</p>
    ${forecast?'<p class="pipeline-note">仅给出方案，不执行模型任务 · 实际 Token 未知 · 最终质量与真实节省未知</p>':''}
    ${view.evidence?.planner_metadata?.coverage_training?'<p class="pipeline-note">ML 标签扩展研究模型：训练包含 AI 标注研究数据；验证集结果不代表独立准确率保证。原拆分与置信度复核门槛保留。</p>':''}
    ${materialSummary(view.materials)}
    ${planningSummary(view)}
    ${view.status==='needs_review'?'<p class="pipeline-note">当前计划或输出上限需要复核；以下预测不构成可执行承诺。</p>':''}
    ${view.planning_audit&&view.planning_audit.status!=='ok'?`<details><summary>任务计划复核依据</summary><pre class="route-debug">${e(JSON.stringify(view.planning_audit,null,2))}</pre></details>`:''}
    ${cards?`<div class="route-grid">${cards}</div>`:view.planning_audit&&view.planning_audit.status!=='ok'?'<div class="pipeline-empty">任务分析尚未通过，未进入方案优化。请根据复核依据补充或调整任务。</div>':'<div class="pipeline-empty">当前约束下没有可行路径。</div>'}
    ${(view.notes||[]).map(n=>`<p class="pipeline-footnote">${e(n)}</p>`).join('')}
    ${(view.candidate_rejections||[]).some(r=>r.reason_code==='QUALITY_UNKNOWN')?'<p class="pipeline-note">候选筛选受阻：模型能力评分、来源或质量门槛尚未齐全。</p>':''}
    <details><summary>查看候选淘汰原因</summary><pre class="route-debug">${e(JSON.stringify({candidate_filter:view.candidate_rejections||[],optimizer:view.rejections||[]},null,2))}</pre></details>
    ${forecast?`<details><summary>查看本次 ML / DL 原始响应</summary><pre class="route-debug">${e(JSON.stringify(view,null,2))}</pre></details>`:''}</section>`;
}

function serviceError(data,status){
  const code=data.error?.code;
  const explanations={
    MATERIAL_CORRUPT:'文件损坏、格式不匹配或无法安全读取。请重新导出文件后上传。',
    MATERIAL_EMPTY_TEXT:'文件中未提取到可用文字。请上传清晰扫描件、可复制文字的 PDF，或补充文本内容。',
    MATERIAL_ENCRYPTED:'文件已加密或需要密码。请解密后另存为 PDF、DOCX 或 XLSX 再上传。',
    MATERIAL_UNSUPPORTED:'不支持该文件格式或内部内容。请另存为 TXT、PDF、DOCX、XLSX、PNG 或 JPEG 后重试。',
    MATERIAL_TOO_LARGE:'文件或解压后的内容超过处理限制。每个文件最多 4 MiB、合计 8 MiB；请减少页数、尺寸或拆分内容。',
    MATERIAL_INVALID_BASE64:'文件传输内容不完整，请重新选择文件后上传。',
    MATERIAL_INVALID:'文件信息无效，请重新选择本地文件后上传。',
    MATERIAL_UNSAFE_ARCHIVE:'文件包含无法安全读取的嵌入内容或外部引用，请另存为普通文档或 PDF 后重试。',
    MATERIAL_DEPENDENCY_UNAVAILABLE:'服务暂时无法读取此类文件。请粘贴文字，或另存为 TXT / CSV 后重试。',
    MATERIAL_OCR_TIMEOUT:'图片文字识别超时，请减少页面或图片尺寸，或直接补充文字。',
    MATERIAL_OCR_FAILED:'图片文字识别失败，请上传更清晰的图片或补充文字。'
  };
  return explanations[code]||`${code||'路径服务暂不可用'}：${data.error?.message||data.error||data.detail||status}`;
}

export function mountRouteWorkbench(container,getPrompt,{recommendationOnly=false}={}) {
  container.innerHTML=`<div class="pipeline-panel-head"><div><h2>${recommendationOnly?'2 · 运行预测并比较方案':'模型路径 · 省钱 / 均衡 / 质量取舍'}</h2>
    <p>先查看完整任务的 Token 预测；满足规划与质量门槛后，再比较推荐方案。</p></div></div>
    <div class="route-controls"><label>评估方式<select class="input" id="route-mode"><option value="recommendation">方案推荐 · 不执行</option>${recommendationOnly?'':'<option value="offline">历史数据 / 模拟 · 零 API</option><option value="live">当前部署模型预览</option>'}</select></label>
      <label>偏好<select class="input" id="route-priority"><option value="balanced">均衡</option><option value="cost_first">节省优先</option><option value="quality_first">质量优先</option></select></label>
      <label>预算 USD<input class="input" id="route-budget" type="number" min="0" step="0.01" value="0.05"/></label>
      <label>每次输出上限<input class="input" id="route-cap" type="number" min="1" max="131072" step="1" value="32768"/></label>
      <label><input id="route-allow-split" type="checkbox" checked/>允许拆分比较</label>
      <button class="btn btn-primary" id="route-preview" type="button">${recommendationOnly?'运行 ML / DL 预测':'计算推荐路径'}</button></div>
    <div class="route-controls"><label>图片 / 文件<input class="input" id="route-files" type="file" multiple accept=".txt,.md,.csv,.json,.pdf,.docx,.xlsx,.png,.jpg,.jpeg"/></label></div>
    <p class="pipeline-footnote">仅方案推荐支持上传：最多 4 个文件，每个 4 MiB，合计 8 MiB。读取实际内容；扫描页、图片及未验证公式会标记待复核。</p>
    ${recommendationOnly?'':`<div class="route-controls"><label>历史问题 / 模拟场景<select class="input" id="route-sample"><option value="">正在读取离线样例…</option></select></label><button class="btn" id="route-load-sample" type="button">载入问题</button></div>
    <p class="pipeline-footnote" id="route-offline-status">离线评估只支持载入的历史问题或标明的 Split 场景；不会调用 LLM。</p>`}
    <div id="route-output" aria-live="polite"><div class="pipeline-empty">填入上方完整 Prompt 后，点击计算查看模型路径。</div></div>`;
  const button=container.querySelector('#route-preview'),output=container.querySelector('#route-output');
  let generation=0,lastKey=null,samples=[];
  const inputKey=()=>JSON.stringify([getPrompt(),...Array.from(container.querySelectorAll('input,select')).map(el=>el.type==='checkbox'?el.checked:el.value),
    Array.from(container.querySelector('#route-files').files||[]).map(f=>[f.name,f.size,f.lastModified])]);
  function invalidate() {
    generation++;
    lastKey=inputKey();
    output.textContent='输入或约束已变更，请重新计算路径。';
  }
  container.querySelectorAll('input').forEach(input=>input.addEventListener('input',invalidate));
  container.querySelectorAll('select').forEach(input=>input.addEventListener('change',invalidate));
  container.querySelector('#route-files').addEventListener('change',invalidate);
  container.querySelector('#route-mode').addEventListener('change',()=>{
    const cap=container.querySelector('#route-cap');cap.max=container.querySelector('#route-mode').value==='live'?'8192':'131072';
    if(Number(cap.value)>Number(cap.max))cap.value=cap.max;
  });
  container.querySelector('#route-load-sample')?.addEventListener('click',()=>{
    const sample=samples.find(s=>s.sample_id===container.querySelector('#route-sample').value);
    if(!sample)return;
    document.getElementById('original-prompt').value=sample.prompt;
    if(document.getElementById('supplementary-material'))document.getElementById('supplementary-material').value='';
    invalidate();
  });
  if(!recommendationOnly)fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}/api/v1/offline/catalog`).then(async response=>{
    if(!response.ok)throw new Error('离线数据尚未配置');
    const catalog=await response.json();samples=catalog.samples;
    container.querySelector('#route-sample').innerHTML=samples.map(s=>`<option value="${e(s.sample_id)}">${e(s.label)} · ${e(s.sample_id.slice(-8))}</option>`).join('');
    container.querySelector('#route-offline-status').textContent=`比较候选 ${catalog.model_ids.length} 个 · 实验质量门槛 ${catalog.minimum_quality} · 支持自由输入；也可载入示例。`;
  }).catch(error=>container.querySelector('#route-offline-status').textContent=error.message);
  // Invalidate visible old recommendations immediately after prompt edits.
  document.getElementById('original-prompt')?.addEventListener('input',invalidate);
  document.getElementById('supplementary-material')?.addEventListener('input',invalidate);
  button.addEventListener('click',async()=>{
    const original_prompt=getPrompt();
    const budget=Number(container.querySelector('#route-budget').value);
    const cap=Number(container.querySelector('#route-cap').value);
    const mode=container.querySelector('#route-mode').value,priority=container.querySelector('#route-priority').value;
    if(!original_prompt.trim()||!Number.isFinite(budget)||budget<0||!Number.isInteger(cap)||cap<1||cap>(mode==='live'?8192:131072)){
      output.textContent='请输入完整 Prompt、有效非负预算及范围内的整数输出上限。';return;
    }
    const ticket=++generation,key=inputKey();
    lastKey=key;
    button.disabled=true;output.textContent='正在读取材料、分析任务并预测 Token…';
    try {
      if(mode==='offline'){
        const {requestDemoPlan,mountDemoWorkbench}=await import('/syh-assets/demo-workbench.js');
        const demo=await requestDemoPlan(original_prompt,{budget});
        if(ticket!==generation||key!==inputKey())return;
        mountDemoWorkbench(output,demo);return;
      }
      const request={schema_version:'1.0',request_id:makeId('routes'),original_prompt,
        constraints:{budget_usd:budget,quality_priority:priority,max_subtasks:4,allow_split:container.querySelector('#route-allow-split').checked},
        generation:{temperature:0,max_output_tokens:cap}};
      const files=container.querySelector('#route-files').files;
      if(files?.length){
        if(mode!=='recommendation')throw new Error('文件上传仅支持方案推荐模式');
        request.attachments=await encodeAttachments(files);
        if(ticket!==generation||key!==inputKey())return;
      }
      const endpoint=mode==='recommendation'?'recommendations':mode==='offline'?'offline/routes':'routes';
      const response=await fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}/api/v1/${endpoint}`,{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request)});
      const data=await response.json();
      if(ticket!==generation||key!==inputKey())return;
      if(!response.ok)throw new Error(serviceError(data,response.status));
      if(data.routing_view_version!=='1.0'||!Array.isArray(data.routes))throw new Error('路径服务返回格式不完整');
      output.innerHTML=renderRoutesHtml(data);
    }catch(error){if(ticket===generation)output.textContent=String(error.message||error);}
    finally{button.disabled=false;}
  });
  return ()=>{if(lastKey!==null&&lastKey!==inputKey())invalidate();};
}
