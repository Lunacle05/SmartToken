/* Genuine dependency graph for the formal V1.0 TaskPlan / Optimization route steps.
 * Edges are read ONLY from depends_on; sequence/order never implies an edge.
 * SVG arrows and a readable task/model/token matrix are both first-class. */
import {escapeHtml} from './utils.js';
import {materialDisplayCopy} from './material-display.js';
import {displayCost} from './cost-display.js';

const dimensionNames={coding:'编程',math:'数学',reasoning:'推理',knowledge:'知识',
  agents:'代理/工具',multilingual:'多语言',multimodal:'多模态',
  instruction_following:'指令遵循（辅助）'};
let graphSerial=0;
const text=value=>escapeHtml(value===null||value===undefined?'':String(value));
const short=(value,count)=>{const s=String(value??'');return s.length>count?s.slice(0,count-1)+'…':s;};
const token=value=>Number.isSafeInteger(value)&&value>=0?value.toLocaleString('zh-CN'):'未知';

export function buildDag(steps,{phase='preview'}={}) {
  steps=materialDisplayCopy(steps);
  if(!Array.isArray(steps)||!steps.length) throw new Error('DAG 需要至少一个任务节点');
  const nodes=new Map();
  for(const step of steps) {
    if(!step||typeof step.subtask_id!=='string'||!step.subtask_id.trim())
      throw new Error('DAG 节点缺少 subtask_id');
    if(nodes.has(step.subtask_id)) throw new Error('DAG 节点重复：'+step.subtask_id);
    if(step.depends_on!==undefined&&!Array.isArray(step.depends_on))
      throw new Error('DAG 节点 depends_on 必须为数组');
    nodes.set(step.subtask_id,{...step,depends_on:step.depends_on||[]});
  }
  const edges=[];
  for(const node of nodes.values()) {
    for(const dep of node.depends_on) {
      if(!nodes.has(dep)) throw new Error('DAG 依赖不存在：'+dep+' → '+node.subtask_id);
      edges.push({from:dep,to:node.subtask_id});
    }
  }
  const depth=new Map(),visiting=[];
  const depthOf=id=>{
    if(depth.has(id))return depth.get(id);
    if(visiting.includes(id))throw new Error('DAG 存在循环依赖：'+[...visiting,id].join(' → '));
    visiting.push(id);
    const value=nodes.get(id).depends_on.reduce((max,dep)=>Math.max(max,depthOf(dep)+1),0);
    visiting.pop();depth.set(id,value);return value;
  };
  for(const id of nodes.keys())depthOf(id);
  const layers=[];
  for(const node of nodes.values())(layers[depth.get(node.subtask_id)]??=[]).push(node);
  return {phase,nodes:[...nodes.values()],edges,layers:layers.map(layer=>layer||[])};
}

/** The ML analysis is independent of the eventual Optimization Direct/Split selection.
 * If the upstream omitted the TaskPlan, we do not manufacture ML output. */
export function taskPlanSteps(taskPlan) {
  if(!taskPlan||typeof taskPlan!=='object')return [];
  if(Array.isArray(taskPlan.subtasks)&&taskPlan.subtasks.length)return taskPlan.subtasks;
  return taskPlan.direct_task?[taskPlan.direct_task]:[];
}

/** Retries can repeat a task ID; graph the latest attempt, preserve every
 * attempt in the execution record table elsewhere. */
export function latestTaskSteps(steps) {
  const unique=new Map();
  for(const s of steps||[]) {
    if(s?.step_kind==='task'&&typeof s.subtask_id==='string')unique.set(s.subtask_id,s);
  }
  return [...unique.values()];
}

export function dagText(dag,{phase=dag.phase||'preview'}={}) {
  const label=phase==='executed'?'执行任务 DAG':'任务 DAG 预览';
  const rows=dag.nodes.map(node=>
    `- ${node.subtask_id} · ${node.instruction||node.function||'任务内容未提供'} · 模型 ${node.model_id||'待分配'}`+
    ` · 依赖：${node.depends_on.join('、')||'无'}`+
    ` · 预测输入 ${token(node.input_tokens_est)} / 输出 ${token(node.output_tokens_est)} Token`);
  const arrows=dag.edges.map(edge=>`${edge.from} → ${edge.to}`);
  return `${label}\n真实依赖边：${arrows.join('；')||'无（Direct 或独立任务）'}\n${rows.join('\n')}`;
}

/** Wrap SVG node text before computing geometry; SVG <text> does not
 * automatically wrap. Full content also appears in the accessible title and
 * the task matrix; nothing may escape a fixed-height node rectangle. */
function svgLines(value,maxChars=31) {
  const result=[];
  for(const logical of String(value??'').split(/\r?\n/)) {
    const chars=Array.from(logical);
    if(!chars.length) {result.push(' ');continue;}
    for(let i=0;i<chars.length;i+=maxChars)result.push(chars.slice(i,i+maxChars).join(''));
  }
  return result.length?result:['未提供'];
}

function graphSvg(dag) {
  const layers=dag.layers;
  const direct=dag.nodes.length===1;
  const maxRows=Math.max(...layers.map(layer=>layer.length));
  const nodeWidth=direct?520:330;
  const titleChars=direct?34:21;
  const modelChars=direct?39:25;
  const linesById=new Map();
  let titleMax=1,modelMax=1;
  for(const node of dag.nodes) {
    const lines={title:svgLines(node.instruction||node.function||'任务说明未返回',titleChars),
      model:svgLines(node.model_id||'待分配',modelChars)};
    linesById.set(node.subtask_id,lines);
    titleMax=Math.max(titleMax,lines.title.length);
    modelMax=Math.max(modelMax,lines.model.length);
  }
  // Keep variable length instructions inside the node. The input prompt can
  // exceed several lines; vertical geometry expands instead of clipping.
  const nodeHeight=95+titleMax*19+modelMax*17;
  const rowPitch=nodeHeight+36,xGap=68,left=18,top=18;
  const width=left*2+layers.length*nodeWidth+(layers.length-1)*xGap;
  const height=top*2+maxRows*nodeHeight+(maxRows-1)*(rowPitch-nodeHeight);
  const placed=new Map();
  for(let level=0;level<layers.length;level++) {
    const layer=layers[level];
    const offset=(maxRows-layer.length)*rowPitch/2;
    layer.forEach((n,i)=>placed.set(n.subtask_id,{
      x:left+level*(nodeWidth+xGap),y:top+offset+i*rowPitch,node:n
    }));
  }
  const markerId=`dag-arrow-${++graphSerial}`;
  const lines=dag.edges.map(edge=>{
    const a=placed.get(edge.from),b=placed.get(edge.to);
    const x1=a.x+nodeWidth,y1=a.y+nodeHeight/2,x2=b.x,y2=b.y+nodeHeight/2;
    const bend=(x2-x1)*.48;
    return `<path class="dag-graph-edge" data-from="${text(edge.from)}" data-to="${text(edge.to)}"
      d="M ${x1} ${y1} C ${x1+bend} ${y1}, ${x2-bend} ${y2}, ${x2-7} ${y2}"
      fill="none" stroke="#648bb6" stroke-width="2.4" marker-end="url(#${markerId})"/>`;
  }).join('');
  const boxes=[...placed.values()].map(({node,x,y})=>{
    const title=node.instruction||node.function||'任务说明未返回';
    const model=node.model_id||'待分配';
    const wrapped=linesById.get(node.subtask_id);
    const tokens=Number.isSafeInteger(node.input_tokens_est)&&Number.isSafeInteger(node.output_tokens_est)
      ?`预测 ${token(node.input_tokens_est)} / ${token(node.output_tokens_est)}`:'Token 尚待预测';
    const titleY=y+44;
    const modelY=titleY+titleMax*19+10;
    const tokenY=modelY+modelMax*17+15;
    const svgText=(parts,base,dy,size,color,weight='400')=>parts.map((part,i)=>
      `<text x="${x+15}" y="${base+i*dy}" font-size="${size}" font-weight="${weight}" fill="${color}">${text(part)}</text>`).join('');
    return `<g class="dag-graph-node" data-node="${text(node.subtask_id)}">
      <title>${text(node.subtask_id)}：${text(title)}；模型 ${text(model)}；依赖 ${text(node.depends_on.join('、')||'无')}</title>
      <rect x="${x}" y="${y}" width="${nodeWidth}" height="${nodeHeight}" rx="12"
        fill="#ffffff" stroke="#c7d8ea" stroke-width="1.6"/>
      <rect x="${x}" y="${y}" width="5" height="${nodeHeight}" rx="2.5" fill="#537eaf"/>
      <text x="${x+15}" y="${y+22}" font-size="16" font-weight="700" fill="#254a74">${text(node.subtask_id)}</text>
      ${svgText(wrapped.title,titleY,19,13,'#26384f')}
      ${svgText(wrapped.model,modelY,17,12,'#416a93','600')}
      <text data-i18n-ui x="${x+15}" y="${tokenY}" font-size="12" fill="#667c94">${text(tokens)}</text>
    </g>`;
  }).join('');
  return `<div class="dag-graph-scroll" tabindex="0" role="region" aria-label="可横向滚动的任务依赖图">
    <svg class="dag-graph ${direct?'dag-graph-single':''}" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"
      role="img" aria-label="依赖关系：${text(dag.edges.map(e=>`${e.from} 到 ${e.to}`).join('、')||'没有依赖边')}" xmlns="http://www.w3.org/2000/svg">
      <defs><marker id="${markerId}" markerWidth="10" markerHeight="10" refX="8" refY="5"
        orient="auto" markerUnits="userSpaceOnUse"><path d="M 1 1 L 8 5 L 1 9 Z" fill="#648bb6"/></marker></defs>
      ${lines}${boxes}
    </svg>
  </div>`;
}

function detailRows(dag,{phase='preview'}={}) {
  const executed=phase==='executed';
  const head=executed?'<th>执行状态</th><th>实际输入 / 输出</th>':'';
  const rows=dag.nodes.map(n=>{
    const instruction=n.instruction||n.function||'尚未返回任务说明';
    const dims=(n.dimensions||[]).map(d=>dimensionNames[d]||d).join('、')||'—';
    const refs=(n.input_refs||[]).join('、')||'未提供';
    const known=Number.isSafeInteger(n.input_tokens_est)&&Number.isSafeInteger(n.output_tokens_est);
    const base=Number.isSafeInteger(n.base_input_tokens_est)?n.base_input_tokens_est:null;
    const transfer=Number.isSafeInteger(n.context_transfer_tokens_est)?n.context_transfer_tokens_est:null;
    const stepCost=n.estimated_step_cost_usd??n.base_task_cost_est_usd;
    const stepCostText=displayCost(stepCost,n);
    const actual=(n.usage_source==='provider'&&n.actual_input_tokens!==null&&n.actual_output_tokens!==null)
      ?`${token(n.actual_input_tokens)} / ${token(n.actual_output_tokens)}`:'未知（无核验回执）';
    return `<tr data-step="${text(n.subtask_id)}"><th scope="row">${text(n.subtask_id)}</th>
      <td data-i18n-skip><strong>${text(instruction)}</strong></td>
      <td>${n.depends_on.map(text).join('、')||'无'}</td>
      <td><strong>${text(n.model_id||'待分配')}</strong></td>
      <td>${token(n.input_tokens_est)} / ${token(n.output_tokens_est)}
        ${base!==null&&transfer!==null?`<small>基础 ${token(base)} + 上游传递 ${token(transfer)}</small>`:''}</td>
      <td>${text(stepCostText)}</td>
      ${executed?`<td>${text(n.execution_status||'未知')}</td><td>${actual}<small>${text(n.usage_source||'unavailable')}</small></td>`:''}</tr>`;
  }).join('');
  return `<div class="dag-matrix-scroll" tabindex="0" role="region" aria-label="每个子任务的模型、依赖与 Token 明细">
    <table class="dag-task-matrix"><thead><tr><th>任务</th><th>任务内容</th><th>依赖</th>
      <th>模型</th><th>预测输入 / 输出</th><th>预计费用</th>${head}</tr></thead><tbody>${rows}</tbody></table>
  </div>`;
}

export function dagHtml(dag,{phase=dag.phase||'preview',showMatrix=true}={}) {
  const isDirect=dag.nodes.length===1&&dag.nodes[0].subtask_id==='DIRECT';
  const caption=phase==='executed'?'执行 DAG':'任务 DAG';
  const summary=isDirect?'Direct · 1 步':`${dag.nodes.length} 个任务 · ${dag.edges.length} 条依赖`;
  return `<figure class="dag-view" aria-label="${caption}">
    <figcaption class="dag-caption"><strong>${caption}</strong><span>${summary}</span></figcaption>
    ${graphSvg(dag)}
    ${showMatrix?detailRows(dag,{phase}):''}
  </figure>`;
}
