/** SmartToken bilingual display language. Source records and user inputs stay
 * untouched; only authored UI labels are translated. No network dependency. */
import {authoredLabels, authoredPattern, professionalLabel} from './ui-language-catalog.js';
const KEY='smarttoken-ui-language';
const labels={
  '参考文件':'Source Files',
  '自动规划：由 ML 判断拆分，DL 预测各模型 Token，Optimization 比较三种策略；不设手工预算、子任务数或输出 Token 上限。':'Automatic planning: ML proposes task decomposition, DL forecasts tokens per model, and Optimization compares three strategies. No manual budget, task-count or output-token ceiling.',
  '输入任务，例如：先计算增长率，然后用中文解释这个增长率。':'Enter a task, e.g., calculate growth and explain it.',
  '请选择策略并查看规划报告。':'Select a strategy and review the plan.',
  '当前没有可行路线':'No feasible route',
  '本次接口尚未返回该结构的预算内候选模型对比依据。':'No budget-verified model shortlist is available for this structure.',
  '这条旧规划没有保存两种结构的独立结果；请重新提交任务，不能从历史卡片推断 Split。':'This older plan has no saved topology comparison. Submit a new task for an accurate Direct/Split comparison.',
  '本路线质量比较分数不足，不能断言质量更优。':'Quality evidence is incomplete; superiority is not established.',
  '质量待核验':'Quality Unverified',
  '未形成独立推荐路线':'Shared Recommendation',
  '策略依据':'Strategy Basis',
  '任务结果':'Task Result',
  '规划结果':'Planning Result',
  '没有可显示的任务 DAG。':'No task DAG available.',
  '当前未保存完整对比':'Complete comparison unavailable',
  '选择报告':'Select Report',
  '未规划':'Not Planned',
  '未经验证':'Unverified',
  '当前查看的 DAG · 模型与 Token':'Selected DAG · Models & Tokens',
  '所选总路线 · 采用模型清单':'Selected Route · Model Assignments',
  '真实执行':'Real Execution',
  '执行异常':'Execution Error',
  '所选模型':'Selected Model',
  '当前已选方案':'Current Selected Plan',
  '等待核验':'Awaiting Verification',
  '数据来源':'Sources',
  '预计价格':'Estimated Price',
  '全部任务记录':'All Task Records','最近任务':'Recent Tasks','实测用量完整':'Verified Usage',
  '分析记录':'Analysis Records','搜索任务':'Search Tasks','按记录筛选':'Filter Records',
  '已同步':'Synced','本机记录':'Local Records','同步失败':'Sync Failed',
  '执行未完成':'Execution Incomplete','正在处理':'Processing','本次分析报告':'Analysis Report',
  '返回统一任务工作台':'Back to Main Workspace',
  '看看你的任务需要多少 Token':'Estimate Tokens for Your Task',
  '1 · 输入要评估的任务':'1 · Task to Evaluate',
  '填入编程测试任务':'Use Coding Example',
  '完整任务 Prompt':'Complete Task Prompt',
  '补充说明 / 文本材料':'Additional Notes / Text Materials',
  '随任务一起提交的文本':'Supporting Text',
  '可粘贴背景或约束；图片和文件可在下方上传。':'Paste background or constraints here; attachments can be added below.',
  '任务分析详情':'Task Analysis Details',
  '当前会话还没有正式分析记录':'No Formal Analysis Yet',
  '返回对话工作台':'Back to Task Workspace',
  '研究与实验工具（非正式用户分析）':'Research & Experimental Tools',
  'LLC 参考预测':'LLC Reference Forecast',
  '正在加载':'Loading','分析结果':'Analysis Results',
  '任务规划完成':'Planning Complete',
  '本次为规划预览，尚未执行模型任务':'Planning preview only; no model executed',
  '任务描述':'Task Description','方案比较':'Plan Comparison',
  '下载报告':'Download Report',
  '查看路线分析 / 局限 / 与其他方案差异':'Route Analysis / Limits / Alternatives',
  '已完成':'Completed',
  '任务工作台':'Task Workspace','运行记录与报告':'History & Reports','报告详情':'Report Details',
  'LLC 执行前预测':'LLC Preflight Forecast','开启新对话':'New Conversation','工作区':'Workspace',
  '最近会话':'Recent Chats','智能模型工作台':'Intelligent Model Workspace','预测工具':'Forecast Tools',
  '还没有对话':'No conversations yet','当前会话':'Current Conversation','当前对话':'Current Conversation',
  '运行记录':'Reports','全部报告':'All Reports','全部记录':'All Records','返回工作台':'Back to Workspace',
  '任务报告':'Task Report','最终方案报告':'Final Plan Report','三策略对比报告':'Strategy Comparison Report',
  '查看规划报告':'View Planning Report','报告中心':'Report Center','返回报告中心':'Back to Reports',
  '返回当前任务':'Return to Task','返回任务':'Return to Task','查看详情':'View Details',
  '下载 MD':'Download MD','下载 PDF':'Download PDF',
  '任务内容':'Task','任务规划完成。请选择策略并查看规划报告。':'Task planning complete. Review the strategies and plan.',
  '① 三种策略总览':'① Strategy Overview','② Direct 与 Split 方案对比':'② Direct vs Split',
  '③ 当前查看的 DAG · 模型与 Token':'③ Selected DAG · Models & Tokens',
  '④ 当前查看路线 · 各 Task 的 Top 3 模型':'④ Top 3 Models by Task',
  '② 所选方案 DAG':'② Selected Plan DAG','所选总路线 · 采用模型清单':'Selected Route · Models',
  '当前方案 DAG · 模型与 Token':'Selected Plan DAG · Models & Tokens',
  '路线结构':'Structure','采用模型':'Models','总预计费用':'Total Est. Cost',
  '预计费用':'Est. Cost','预计总费用 · USD':'Est. Total Cost · USD',
  '预计费用 / 实际费用':'Estimated / Actual Cost','实测费用':'Actual Cost',
  'Token 预测':'Token Forecast','预测 Token':'Estimated Tokens','总 Token':'Total Tokens',
  '总预计费用':'Total Estimated Cost','输入 Token':'Input Tokens','输出 Token':'Output Tokens',
  '上游传递 Token':'Upstream Tokens','预计输入 / 输出':'Est. Input / Output',
  '预计输入 / 输出 Token':'Est. Input / Output Tokens',
  '完整历史质量覆盖':'Historical Quality Coverage',
  '同版独立分项完整覆盖':'Same-protocol Coverage',
  '质量证据':'Quality Evidence','质量证据说明':'Quality Evidence Notes',
  '任务 / 模型':'Task / Model','任务':'Task','依赖':'Dependencies','模型':'Model',
  '输出':'Output','输入':'Input','所需能力':'Required Capabilities',
  '预计费用':'Estimated Cost','预计费用 USD':'Estimated Cost (USD)',
  '任务内容未返回':'Task details unavailable','未提供':'Not available',
  '未标注':'Unspecified','无':'None','未知':'Unknown','待核验':'Unverified',
  '不可行或未生成':'Unavailable','可选方案':'Alternative',
  '当前方案':'Current Plan','已选':'Selected','手动选择':'Manually Selected',
  '策略推荐':'Recommended','可行备选':'Feasible Alternative',
  '选择方案':'Choose Plan','选用此结构':'Select This Structure',
  '当前策略':'Current Strategy','按此策略查看':'View This Strategy',
  '省钱优先':'Cost First','均衡推荐':'Balanced','质量优先':'Quality First',
  '省钱':'Cost','均衡':'Balanced','质量':'Quality',
  '均衡排序依据':'Balanced Ranking','质量排序依据':'Quality Ranking',
  '省钱排序依据':'Cost Ranking','未形成独立推荐路线':'Shared Recommendation',
  '部分维度质量待核验':'Partial Quality Evidence',
  '规划结果':'Planning Result','执行所选方案':'Execute Selected Plan',
  '开始执行':'Run','更新执行状态':'Refresh Run Status','查看本次报告':'View Report',
  '已提交':'Submitted','测试执行':'Test Execution','真实执行':'Real Execution',
  '运行报告':'Run Report','正在处理':'Processing','未执行':'Not Executed',
  '当前查看路线':'Current Route','各 Task · Top 3 模型选择依据':'Top 3 Evidence by Task',
  '查看前三名模型的能力与费用':'View Top 3 Model Evidence',
  '任务 DAG':'Task DAG','执行 DAG':'Execution DAG',
  '执行结构':'Execution Structure','生成时间':'Created',
  '任务结果':'Task Result','模型规划':'Model Planning',
  '执行与回执':'Execution & Receipts','执行情况':'Execution Status',
  '正在读取任务记录…':'Loading Task Record…',
  '预算 USD':'Budget USD','高级设置':'Advanced Settings','最大子任务数':'Max Subtasks',
  '允许拆分':'Allow Split','输出 Token 上限':'Output Token Limit',
  '发送消息':'Send Message','输入你的任务':'Enter Your Task','输入一个任务，':'Enter a task,',
  '比较三种模型规划。':'compare three model plans.',
  '执行摘要':'Executive Summary','关键发现':'Key Findings',
  '优化建议与实施步骤':'Recommendations & Steps','实施路线图':'Implementation Roadmap',
  '方法与数据说明':'Methods & Data','计划详情':'Plan Details',
  '当前采用的 DAG · 模型与 Token':'Selected DAG · Models & Tokens',
  '所选路线 · 子任务 / 模型 / Token':'Chosen Route · Tasks / Models / Tokens',
  '任务拆分 DAG':'Task Breakdown DAG',
  '任务拆分与 Token 预测（附录）':'Task Breakdown & Token Estimates (Appendix)',
  '正式选路':'Executed Route','状态':'Status','实际输入/输出':'Actual Input/Output',
  '本路线采用模型':'Assigned Model','预计输入 / 输出 Token':'Est. Input / Output Tokens',
  '数据来源与限制':'Sources & Limitations','结论与限制':'Conclusions & Limitations',
  '执行与证据':'Execution & Evidence','完成':'Completed','失败':'Failed',
  '等待执行回执':'Awaiting Execution Receipt','未选择策略':'No Strategy Selected',
  '正在分析':'Analyzing','已分析':'Analyzed','准备执行':'Preparing',
  '已执行':'Executed','执行记录':'Run Record','已取消':'Cancelled',
  '测试执行已完成':'Test Run Completed',
  '技术详情':'Technical Details','选择结构':'Select Structure',
  '原始任务':'Original Task','任务说明':'Task Details',
  '实际 Token':'Actual Tokens','单价':'Unit Price',
  '推理':'Reasoning','数学':'Math','知识':'Knowledge','编程':'Coding',
  '工具代理':'Agents','多语言':'Multilingual','多模态':'Multimodal',
  '指令遵循':'Instruction Following','质量未知':'Unknown Quality','未取得完整历史质量证据':'Incomplete Historical Quality',
  '真实依赖边':'Dependency Edges','没有依赖边':'No Dependencies',
  '优化客服回答':'Improve Support Answers','编程与复利计算':'Coding & Compound Interest',
  '订单分析 · 四步 DAG':'Order Analysis · Four-step DAG'
};
Object.assign(labels,authoredLabels);
// Support normalized copy as well as authored strings in older saved reports.
for(const [source,translation] of Object.entries(labels)){
  const normalized=professionalLabel(source);
  if(!(normalized in labels))labels[normalized]=translation;
}
const patterns=[
  [/^最终方案报告 · (.+)$/,(_,task)=>`Final Plan Report · ${task}`],
  [/^运行报告 · (.+)$/,(_,task)=>`Run Report · ${task}`],
  [/^模型规划 · (.+)$/,(_,task)=>`Model Planning · ${task}`],
  [/^与(省钱|均衡|质量)同路$/,(_,pref)=>`Shares the ${labels[pref]||pref} route`],
  [/^与(省钱|均衡|质量)同路 · 质量证据不足$/,(_,pref)=>`Shares the ${labels[pref]||pref} route · insufficient quality evidence`],
  [/^任务规划完成。请选择策略并查看规划报告。$/,()=>`Planning complete. Select a strategy to view the plan.`],
  [/^所需能力：(.*)$/,
    (_,value)=>`Required capabilities: ${value.split('、').map(item=>labels[item]||item).join(', ')}`],
  [/^依赖：(.*)$/,
    (_,value)=>`Depends on: ${value==='无'?'None':value}`],
  [/^预计 ([\d,]+) \/ ([\d,]+)$/,
    (_,a,b)=>`Est. ${a} / ${b}`],
  [/^您已手动选择 (Direct|Split) 作为当前规划方案，正在与 (Direct|Split) 进行对比。$/,
    (_,a,b)=>`You selected ${a} as the current plan; comparing it with ${b}.`],
  [/^当前规划采用 (Direct|Split)，正在与 (Direct|Split) 进行对比。$/,
    (_,a,b)=>`Current plan: ${a}. Comparing with ${b}.`],
  [/^与(省钱|均衡|质量)同路；(.*)$/,
    (_,a,b)=>`Shares the ${labels[a]||a} route; ${translateText(b,'en')}`],
  [/^(\d+) 条已推荐路线 · (\d+|—) 个规划候选模型$/,
    (_,a,b)=>`${a} recommended routes · ${b} planning models`],
  [/^Split · (\d+) 步$/ ,(_,n)=>`Split · ${n} steps`],
  [/^Direct · 1 步$/ ,()=>`Direct · 1 step`],
  [/^(\d+) 个任务 · (\d+) 条依赖$/ ,(_,a,b)=>`${a} tasks · ${b} dependencies`],
  [/^共 (\d+) 条记录$/ ,(_,a)=>`${a} records`],
  [/^预计 (\d+) Token$/,(_,n)=>`Estimated ${n} tokens`],
  [/^查看前 3 名模型的能力与费用$/,()=>`View Top 3 Models & Costs`],
  [/^([A-Za-z0-9-]+) · 查看前 3 名模型的能力与费用$/,(_,task)=>`${task} · View Top 3 Models`],
  [/^([A-Za-z0-9-]+) · 查看模型排名、能力与预计费用$/,(_,task)=>`${task} · View Model Ranking & Costs`],
  [/^基础 ([\d,]+) \+ 上游传递 ([\d,]+)$/,(_,a,b)=>`Base ${a} + upstream ${b}`],
  [/^([\d,]+) 个任务 · 各展示最多 3 个模型$/,(_,n)=>`${n} tasks · up to 3 models each`]
];
let current='zh';
export function getLanguage(){
  if(typeof window!=='undefined'){
    try {const saved=window.localStorage?.getItem(KEY); if(saved==='en'||saved==='zh')return saved;}catch{}
  }
  return current;
}
export function translateText(value,lang=getLanguage()){
  const text=String(value??'');
  const leading=text.match(/^\s*/)?.[0]||'';
  const trailing=text.match(/\s*$/)?.[0]||'';
  const core=text.trim();
  const normalized=professionalLabel(core);
  const exact=Object.hasOwn(labels,core)?labels[core]:Object.hasOwn(labels,normalized)?labels[normalized]:null;
  if(lang!=='en')return exact?leading+professionalLabel(core)+trailing:text;
  if(exact)return leading+exact+trailing;
  const authored=authoredPattern(core,part=>translateText(part,lang));
  if(authored!==null)return leading+authored+trailing;
  for(const [regex,fn] of patterns){if(regex.test(core))return leading+core.replace(regex,fn)+trailing;}
  // Compose only complete registered sentences/labels. An unknown Chinese
  // fragment prevents composition, preserving external text verbatim.
  const sentences=core.match(/[^。]+。|[^。]+$/g);
  if(sentences?.length>1){
    const rendered=sentences.map(part=>translateText(part,lang));
    if(rendered.every(part=>!/[\u3400-\u9fff]/.test(part)))
      return leading+rendered.join(' ')+trailing;
  }
  const punct=core.match(/^(.+?)([。：；])$/s);
  if(punct){
    const rendered=translateText(punct[1],lang);
    if(rendered!==punct[1]&&!/[\u3400-\u9fff]/.test(rendered))
      return leading+rendered+({'。':'.','：':':','；':';'}[punct[2]])+trailing;
  }
  const parts=core.split(/( · |、)/);
  if(parts.length>1){
    const translated=parts.map((part,i)=>i%2?part==='、'?', ':part.startsWith('。')?'. ':part:translateText(part,lang));
    if(translated.every((part,i)=>i%2||!/[\u3400-\u9fff]/.test(part)))
      return leading+translated.join('').replace(/\. $/,'.')+trailing;
  }
  return text;
}
const originals=new WeakMap();
function translateNode(node,lang){
  let entry=originals.get(node);
  if(!entry || (node.nodeValue!==entry.rendered && node.nodeValue!==entry.original))
    entry={original:node.nodeValue,rendered:node.nodeValue};
  const translated=translateText(entry.original,lang);
  entry.rendered=translated;
  originals.set(node,entry);
  if(node.nodeValue!==translated)node.nodeValue=translated;
}
const attributes=new WeakMap();
const skipped='script,style,noscript,pre,code,[data-i18n-skip],.message-user,.history-title,.record-error,#language-toggle';
const protectedContainers='svg,.assistant-text';
function protectedNode(el){
  if(el?.closest?.(skipped)||el?.matches?.(skipped))return true;
  return !!el?.closest?.(protectedContainers)&&!el?.closest?.('[data-i18n-ui]');
}
function translateAttributes(el,lang){
  if(!attributes.has(el))attributes.set(el,{});
  const saved=attributes.get(el);
  for(const attr of ['placeholder','title','aria-label']){
    if(!el.hasAttribute?.(attr)){delete saved[attr];continue;}
    const value=el.getAttribute(attr);
    let entry=saved[attr];
    if(!entry||(value!==entry.original&&value!==entry.rendered))
      entry={original:value,rendered:value};
    const translated=translateText(entry.original,lang);
    entry.rendered=translated;saved[attr]=entry;
    if(value!==translated)el.setAttribute(attr,translated);
  }
}
function visit(el,lang) {
  if(!el||el.nodeType!==1)return;
  if(el.closest?.(skipped)||el.matches?.(skipped))return;
  if(protectedNode(el)){
    for(const ui of el.querySelectorAll?.('[data-i18n-ui]')||[])visit(ui,lang);
    return;
  }
  translateAttributes(el,lang);
  // Input values and authored placeholders have different owners.
  if(el.matches?.('textarea,input,select')){
    if(el.matches?.('select'))for(const child of el.childNodes||[])if(child.nodeType===1)visit(child,lang);
    return;
  }
  for(const child of el.childNodes||[]){
    if(child.nodeType===3){
      translateNode(child,lang);
    } else if(child.nodeType===1)visit(child,lang);
  }
}
export function applyLanguage(root=typeof document!=='undefined'?document.body:null) {
  if(typeof document==='undefined')return;
  const lang=getLanguage();current=lang;
  document.documentElement.lang=lang==='en'?'en':'zh-CN';
  if(root)visit(root,lang);
  const button=document.getElementById('language-toggle');
  if(button){
    const label=lang==='en'?'EN / 中文':'中文 / EN';
    const hint=lang==='en'?'Switch to Chinese':'切换至英文';
    if(button.textContent!==label)button.textContent=label;
    if(button.getAttribute('aria-label')!==hint)button.setAttribute('aria-label',hint);
    if(button.getAttribute('title')!==hint)button.setAttribute('title',hint);
    button.dataset.language=lang;
  }
}
export function setLanguage(lang){
  if(lang!=='zh'&&lang!=='en')return;
  current=lang;
  if(typeof window!=='undefined'){
    try{window.localStorage?.setItem(KEY,lang);}catch{}
    window.dispatchEvent(new CustomEvent('smarttoken:languagechange',{detail:{language:lang}}));
  }
  applyLanguage();
}
export function installLanguageObserver(){
  if(typeof document==='undefined')return;
  applyLanguage();
  if(typeof MutationObserver==='undefined')return;
  const obs=new MutationObserver(changes=>{
    const lang=getLanguage();
    for(const change of changes){
      if(change.type==='characterData'){
        const text=change.target;
        if(protectedNode(text.parentElement)||text.parentElement?.closest?.('textarea,input'))continue;
        translateNode(text,lang);
      } else if(change.type==='attributes'){
        if(!protectedNode(change.target))translateAttributes(change.target,lang);
      } else {
        for(const node of change.addedNodes){
          if(node.nodeType===1)visit(node,lang);
          else if(node.nodeType===3&&!protectedNode(node.parentElement)&&!node.parentElement?.closest?.('textarea,input')) {
            translateNode(node,lang);
          }
        }
      }
    }
  });
  obs.observe(document.getElementById('app')||document.body,{childList:true,subtree:true,characterData:true,
    attributes:true,attributeFilter:['placeholder','title','aria-label']});
  return obs;
}
