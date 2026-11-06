/** Request history for pipeline task plans. */
import {getWorkflow,updateWorkflow} from '../core/store.js';
import {makeId} from '../core/utils.js';

const MAX_HISTORY = 20;

export function appendPlanHistory(sessionId,bundle,source='manual') {
  if (!bundle?.plans?.length) throw new Error('Cannot record an empty task plan bundle');
  const workflow=getWorkflow(sessionId)||{};
  const first=bundle.plans[0];
  const entry={
    id:makeId('plan'),
    createdAt:new Date().toISOString(),
    promptId:first.prompt_id,
    originalPrompt:first.original_prompt,
    source,
    bundle:JSON.parse(JSON.stringify(bundle)),
  };
  const history=[entry,...(workflow.planHistory||[])];
  const deduped=[];
  const seen=new Set();
  for (const item of history) {
    const key=`${item.promptId}::${item.createdAt}`;
    if (seen.has(key)) continue;
    seen.add(key);
    deduped.push(item);
  }
  updateWorkflow(sessionId,{planHistory:deduped.slice(0,MAX_HISTORY)});
  return entry;
}

export function getPlanHistory(sessionId) {
  return (getWorkflow(sessionId)||{}).planHistory || [];
}

export function selectPlanHistory(sessionId,historyId) {
  const workflow=getWorkflow(sessionId)||{};
  const entry=(workflow.planHistory||[]).find(item=>item.id===historyId);
  if (!entry) throw new Error('Request history entry not found');
  const plan=entry.bundle.plans.find(item=>item.prompt_id===entry.promptId) || entry.bundle.plans[0];
  updateWorkflow(sessionId,{
    promptId:plan.prompt_id,
    selectedPromptId:plan.prompt_id,
    originalPrompt:plan.original_prompt,
    planBundle:entry.bundle,
    predictions:null,
    execution:null,
    planSource:`history · ${entry.source}`,
  });
  return entry;
}
