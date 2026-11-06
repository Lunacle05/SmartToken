/** TaskPlan DAG renderer for the LLC web pipeline. */
import {escapeHtml} from '../core/utils.js';

const NODE_WIDTH = 224;
const NODE_HEIGHT = 136;
const COLUMN_GAP = 72;
const ROW_GAP = 30;
const PADDING = 26;
const zoomByContainer = new WeakMap();

function statusRank(status='') {
  if (status === 'failed') return 4;
  if (status === 'running') return 3;
  if (status === 'queued') return 2;
  if (status === 'completed') return 1;
  return 0;
}

function averageConfidence(step) {
  const values=Object.values(step.dimension_confidence || {});
  if (!values.length) return null;
  return values.reduce((sum,value)=>sum+Number(value),0)/values.length;
}

function inputRefsFor(step, plan) {
  const refs=['original_prompt'];
  if (Array.isArray(step.input_refs)) refs.push(...step.input_refs);
  if (Array.isArray(step.context_from)) {
    for (const context of step.context_from) {
      if (context?.step_id) refs.push(`${context.step_id}.output`);
    }
  }
  if (!refs.length && !Array.isArray(plan.input_refs)) refs.push('original_prompt');
  return [...new Set(refs.filter(Boolean))];
}

export function buildDagModel(plan, execution=null) {
  if (!plan || !Array.isArray(plan.subtasks) || !plan.subtasks.length) {
    return {valid:false, error:'No valid task plan'};
  }
  const steps=[...plan.subtasks].sort((a,b)=>(a.order||0)-(b.order||0));
  const byId=new Map(steps.map(step=>[step.step_id,step]));
  const depths=new Map();
  const depthOf=(step,seen=new Set()) => {
    if (depths.has(step.step_id)) return depths.get(step.step_id);
    if (seen.has(step.step_id)) throw new Error(`Cyclic dependency at ${step.step_id}`);
    seen.add(step.step_id);
    const deps=(step.depends_on||[]).map(id=>{
      const dep=byId.get(id);
      if (!dep) throw new Error(`Unknown dependency ${id}`);
      return dep;
    });
    const depth=deps.length ? Math.max(...deps.map(dep=>depthOf(dep,seen)+1)) : 0;
    depths.set(step.step_id,depth);
    return depth;
  };
  steps.forEach(step=>depthOf(step));

  const columns=[];
  for (const step of steps) {
    const depth=depths.get(step.step_id);
    columns[depth] ||= [];
    columns[depth].push(step);
  }
  const filledColumns=columns.map(column=>column || []);
  const nodes=[];
  filledColumns.forEach((column,columnIndex)=>{
    column.forEach((step,rowIndex)=>{
      const status=execution?.steps?.find(item=>item.step_id===step.step_id)?.status || '';
      const confidence=averageConfidence(step);
      nodes.push({
        id:step.step_id,
        label:steps.length===1 ? `DIRECT · ${step.step_id}` : step.step_id,
        instruction:step.prompt_template || '',
        dimensions:[...(step.dimensions||[])],
        confidence:confidence===null ? null : Number(confidence.toFixed(3)),
        inputRefs:inputRefsFor(step,plan),
        dependsOn:[...(step.depends_on||[])],
        status,
        x:PADDING+columnIndex*(NODE_WIDTH+COLUMN_GAP),
        y:PADDING+rowIndex*(NODE_HEIGHT+ROW_GAP),
      });
    });
  });

  const edges=[];
  for (const step of steps) {
    for (const dep of step.depends_on||[]) {
      edges.push({from:dep,to:step.step_id,label:`${dep} → ${step.step_id}`});
    }
  }
  const maxColumn=filledColumns.length-1;
  const maxRows=Math.max(...filledColumns.map(column=>column.length));
  return {
    valid:true,
    direct:steps.length===1,
    nodes,
    edges,
    width:PADDING*2+(maxColumn+1)*NODE_WIDTH+maxColumn*COLUMN_GAP,
    height:PADDING*2+maxRows*NODE_HEIGHT+(maxRows-1)*ROW_GAP,
    nodeWidth:NODE_WIDTH,
    nodeHeight:NODE_HEIGHT,
  };
}

function nodeStatusClass(node) {
  if (node.status==='failed') return ' failed';
  if (node.status==='running') return ' running';
  if (node.status==='queued') return ' queued';
  if (node.status==='completed') return ' completed';
  return '';
}

function nodeHtml(node) {
  const confidence=node.confidence===null ? '—' : String(node.confidence);
  const refs=node.inputRefs.length ? node.inputRefs.join(', ') : '—';
  return `
    <div class="dag-node-head">
      <strong>${escapeHtml(node.label)}</strong>
      <span class="dag-status">${escapeHtml(node.status || 'plan')}</span>
    </div>
    <p class="dag-instruction">${escapeHtml(node.instruction)}</p>
    <div class="dag-dimensions">${node.dimensions.map(d=>`<span>${escapeHtml(d)}</span>`).join('')}</div>
    <div class="dag-meta"><span>conf</span><strong>${escapeHtml(confidence)}</strong></div>
    <div class="dag-meta"><span>refs</span><strong>${escapeHtml(refs)}</strong></div>`;
}

export function renderDagView(container, plan, execution=null, {onSelect=null, selectedId=null}={}) {
  if (!container) return false;
  container.replaceChildren();
  let model;
  try {model=buildDagModel(plan,execution);}
  catch (error) {
    container.innerHTML=`<div class="dag-error" role="alert">DAG 校验失败：${escapeHtml(error.message)}</div>`;
    return false;
  }
  if (!model.valid) {
    container.innerHTML='<div class="dag-empty">暂无任务计划</div>';
    return false;
  }

  const root=document.createElement('div');
  root.className='dag-root';
  const controls=document.createElement('div');
  controls.className='dag-controls';
  const zoomOut=document.createElement('button');
  zoomOut.type='button';
  zoomOut.className='btn btn-quiet dag-zoom-out';
  zoomOut.setAttribute('aria-label','Zoom out DAG');
  zoomOut.textContent='−';
  const zoomReset=document.createElement('button');
  zoomReset.type='button';
  zoomReset.className='btn btn-quiet dag-zoom-reset';
  zoomReset.setAttribute('aria-label','Reset DAG zoom');
  zoomReset.textContent='100%';
  const zoomIn=document.createElement('button');
  zoomIn.type='button';
  zoomIn.className='btn btn-quiet dag-zoom-in';
  zoomIn.setAttribute('aria-label','Zoom in DAG');
  zoomIn.textContent='+';
  controls.append(zoomOut,zoomReset,zoomIn);

  const viewport=document.createElement('div');
  viewport.className='dag-viewport';
  viewport.tabIndex=0;
  viewport.setAttribute('role','region');
  viewport.setAttribute('aria-label','Draggable DAG viewport');
  const sizer=document.createElement('div');
  sizer.className='dag-sizer';
  const surface=document.createElement('div');
  surface.className='dag-surface';
  const zoom=zoomByContainer.get(container)||1;
  const applyZoom=(value)=>{
    const next=Math.min(1.5,Math.max(0.5,value));
    zoomByContainer.set(container,next);
    surface.style.transform=`scale(${next})`;
    surface.style.transformOrigin='top left';
    sizer.style.width=`${Math.ceil(model.width*next)}px`;
    sizer.style.height=`${Math.ceil(model.height*next)}px`;
    zoomReset.textContent=`${Math.round(next*100)}%`;
  };
  surface.style.width=`${model.width}px`;
  surface.style.height=`${model.height}px`;
  sizer.style.width=`${model.width}px`;
  sizer.style.height=`${model.height}px`;
  surface.setAttribute('role','group');
  surface.setAttribute('aria-label',model.direct?'Direct task DAG':'Task dependency DAG');

  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.classList.add('dag-edges');
  svg.setAttribute('viewBox',`0 0 ${model.width} ${model.height}`);
  svg.setAttribute('width',String(model.width));
  svg.setAttribute('height',String(model.height));
  svg.setAttribute('aria-hidden','true');
  const defs=document.createElementNS('http://www.w3.org/2000/svg','defs');
  const marker=document.createElementNS('http://www.w3.org/2000/svg','marker');
  marker.setAttribute('id','dag-arrow');
  marker.setAttribute('viewBox','0 0 10 10');
  marker.setAttribute('refX','9');
  marker.setAttribute('refY','5');
  marker.setAttribute('markerWidth','6');
  marker.setAttribute('markerHeight','6');
  marker.setAttribute('orient','auto-start-reverse');
  const path=document.createElementNS('http://www.w3.org/2000/svg','path');
  path.setAttribute('d','M 0 0 L 10 5 L 0 10 z');
  path.setAttribute('fill','#8f9cad');
  marker.append(path);
  defs.append(marker);
  svg.append(defs);
  const nodeMap=new Map(model.nodes.map(node=>[node.id,node]));
  for (const edge of model.edges) {
    const from=nodeMap.get(edge.from);
    const to=nodeMap.get(edge.to);
    if (!from || !to) continue;
    const x1=from.x+model.nodeWidth;
    const y1=from.y+model.nodeHeight/2;
    const x2=to.x;
    const y2=to.y+model.nodeHeight/2;
    const mid=(x1+x2)/2;
    const path=document.createElementNS('http://www.w3.org/2000/svg','path');
    path.setAttribute('d',`M ${x1} ${y1} C ${mid} ${y1}, ${mid} ${y2}, ${x2} ${y2}`);
    path.classList.add('dag-edge');
    const title=document.createElementNS('http://www.w3.org/2000/svg','title');
    title.textContent=edge.label;
    path.append(title);
    svg.append(path);
  }
  surface.append(svg);

  for (const node of model.nodes) {
    const button=document.createElement('button');
    button.type='button';
    button.className='dag-node'+nodeStatusClass(node)+(selectedId===node.id?' selected':'');
    button.style.left=`${node.x}px`;
    button.style.top=`${node.y}px`;
    button.style.width=`${model.nodeWidth}px`;
    button.style.height=`${model.nodeHeight}px`;
    button.innerHTML=nodeHtml(node);
    button.setAttribute('aria-label',`${node.label}: ${node.instruction}`);
    if (onSelect) button.addEventListener('click',()=>onSelect(node));
    surface.append(button);
  }
  viewport.append(sizer,surface);
  root.append(controls,viewport);
  container.append(root);
  applyZoom(zoom);

  zoomOut.addEventListener('click',()=>applyZoom((zoomByContainer.get(container)||1)-0.1));
  zoomIn.addEventListener('click',()=>applyZoom((zoomByContainer.get(container)||1)+0.1));
  zoomReset.addEventListener('click',()=>applyZoom(1));

  let dragState=null;
  viewport.addEventListener('pointerdown',event=>{
    if(event.target.closest('.dag-node'))return;
    event.preventDefault();
    dragState={x:event.clientX,y:event.clientY,left:viewport.scrollLeft,top:viewport.scrollTop};
    viewport.classList.add('dragging');
  });
  viewport.addEventListener('pointermove',event=>{
    if(!dragState)return;
    viewport.scrollLeft=dragState.left-(event.clientX-dragState.x);
    viewport.scrollTop=dragState.top-(event.clientY-dragState.y);
  });
  const endDrag=()=>{dragState=null;viewport.classList.remove('dragging');};
  viewport.addEventListener('pointerup',endDrag);
  viewport.addEventListener('pointercancel',endDrag);
  return true;
}
