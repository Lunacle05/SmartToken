/** UI-side selection of a preference, not an undocumented V1.0 route lock. */
export const STRATEGIES = Object.freeze([
  { key:'cost_first', name:'省钱优先', short:'省钱', rationale:'优先压低满足约束后的完整预测费用' },
  { key:'balanced', name:'均衡推荐', short:'均衡', rationale:'在有质量证据时比较质量与完整费用' },
  { key:'quality_first', name:'质量优先', short:'质量', rationale:'在预算内优先比较有证据支持的模型质量' }
]);

export function routeSignature(route) {
  if (!route || !Array.isArray(route.steps)) return null;
  return `${route.plan_type}|${route.steps.map(s => `${s.subtask_id}:${s.model_id}`).join(',')}`;
}

export function preferenceRoute(preview, preference) {
  const group=(preview?.recommendations||[]).find(r=>r.preference===preference);
  if(group) return group.route || group.routes?.[0] || null;
  // Older Optimization responses omit recommendation groups when quality cannot be scored.
  // Reusing the first available route is explicit, not three invented allocations.
  return preview?.routes?.[0] || null;
}

/** A user can inspect Direct or Split without first selecting any strategy card.
 * This is an *offline planning preview*, not a formal /run route lock.
 * The reference preference is explicit, so a structure-only click cannot
 * invent a model allocation or silently force Split to win. */
export function resolveDisplayRoute(preview, preference='balanced', topologyChoice='auto') {
  const recommended=preferenceRoute(preview,preference);
  if(topologyChoice!=='direct'&&topologyChoice!=='split')
    return {route:recommended,topologyChoice:'auto',source:'strategy_recommendation',recommended};
  const option=preview?.topology_comparison_by_preference?.[preference]?.structures?.[topologyChoice];
  if(option?.status==='feasible'&&option.route?.plan_type===topologyChoice&&option.route.steps?.length)
    return {route:option.route,topologyChoice,source:'manual_structure_preview',recommended};
  return {route:recommended,topologyChoice:'auto',source:'strategy_recommendation',recommended,
    invalidReason:option?.reason||'所选结构在当前预算或任务条件下不可行'};
}

export function selectedRoute(preview, preference) {
  return preferenceRoute(preview, preference);
}

/** Preview may drift between display and execution, so do not claim locked route. */
export function routeMatchesExecution(route, view) {
  if (!route || !view || !Array.isArray(view.steps)) return null;
  const execution=view.steps.filter(s=>s.step_kind==='task');
  const physical=execution.length?execution:view.steps.filter(s=>s.step_kind!=='overhead');
  // Retry attempts may repeat subtask_id; compare the final assignment per task,
  // while the full attempted calls remain visible in the usage ledger.
  const latest=new Map();
  for(const step of physical) latest.set(step.subtask_id,step);
  const target=route.steps||[];
  if (latest.size!==target.length) return false;
  const actual=[...latest.values()].map(s=>`${s.subtask_id}:${s.model_id}`).sort();
  const planned=target.map(s=>`${s.subtask_id}:${s.model_id}`).sort();
  return actual.every((s,i)=>s===planned[i]);
}

export function createPreferenceRequest(original, preference, requestId) {
  if(!STRATEGIES.some(x=>x.key===preference)) throw Error('未知的优化偏好');
  return {
    ...original, request_id:requestId,
    constraints:{...original.constraints,quality_priority:preference}
  };
}
