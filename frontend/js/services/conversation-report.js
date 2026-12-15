/** A conversation snapshot retains every turn's planning evidence independently. */
import {buildAnalysisReport} from './smarttoken-report.js';
import {materialDisplayCopy} from '../core/material-display.js';
import {makeId} from '../core/utils.js';
import {STRATEGIES} from '../core/route-choice.js';

export const isConversationReport=report=>report?.report_purpose==='conversation';

/** Restore the public route-view projection, without persisting a second raw preview. */
export function reportPreviewFromAnalysis(report) {
  const opt=report.optimization||{},routes=report.routes||opt.routes||[];
  // Older saved selections omitted status. Recover only complete route snapshots;
  // an explicit failure or in-progress status must always remain authoritative.
  const savedStatus=report.request?.status??report.status??opt.status;
  const complete=routes.length>0&&routes.every(route=>
    ['direct','split'].includes(route.plan_type)&&Array.isArray(route.steps)&&route.steps.length>0&&
    route.steps.every(step=>step.subtask_id&&step.model_id&&
      Number.isFinite(step.input_tokens_est)&&step.input_tokens_est>=0&&
      Number.isFinite(step.output_tokens_est)&&step.output_tokens_est>=0));
  const recovered=savedStatus==null&&!report.error&&complete;
  const recommendations=STRATEGIES.map(({key})=>({preference:key,
    route:routes.find(route=>route.preferences?.includes(key))||routes[0]||null}));
  return materialDisplayCopy({
    ...opt,routing_view_version:'1.0',request_id:report.request?.request_id,
    status:recovered?'ready':savedStatus,
    ...(recovered?{recovery_status_basis:'complete_saved_route_snapshot'}:{}),
    planning_only:report.request?.planning_only===true||opt.planning_only===true,
    planning_model_count:report.request?.planning_model_count??opt.planning_model_count,
    callable_model_count:report.request?.callable_model_count,
    original_prompt:report.task_prompt,routes,recommendations,
    task_plan:report.task_plan,planning_diagnostics:report.planning_diagnostics,materials:report.materials
  });
}

export function buildConversationReport({session,integrations={},reportId=null,createdAt=null}) {
  if(!session?.id)throw new Error('Conversation report requires a session');
  const stamp=createdAt||new Date().toISOString();
  const messages=materialDisplayCopy((session.messages||[]).map(message=>({
    id:message.id,role:message.role,content:message.content??'',createdAt:message.createdAt??null
  })));
  const orderedIds=[...new Set([...messages.map(message=>message.id),...Object.keys(integrations)])];
  const turns=orderedIds.flatMap(messageId=>{
    const data=integrations[messageId];
    if(!data?.preview||!data?.request)return [];
    const report=buildAnalysisReport({session,request:data.request,preview:data.preview,
      selectedPreference:data.selectedPreference||data.request.constraints?.quality_priority||'balanced',
      selectedTopology:data.selectedTopology||'auto',selectionMode:data.selectionMode||'strategy',
      reportId:data.reportId||makeId('turn'),createdAt:data.reportCreatedAt||stamp});
    return [{message_id:messageId,report}];
  });
  if(!turns.length)throw new Error('This conversation has no saved analysis results');
  const latest=turns.at(-1).report;
  return materialDisplayCopy({
    id:reportId||makeId('rep'),sessionId:session.id,createdAt:stamp,
    type:'analysis_preview',source:'smarttoken_conversation',report_purpose:'conversation',
    title:'对话报告 · '+(session.title||'当前任务'),scenario:session.title||'当前任务',
    executed:false,request:latest.request,selection:latest.selection,
    task_prompt:latest.task_prompt,metrics:latest.metrics,turn_count:turns.length,
    conversation_messages:messages,conversation_turns:turns
  });
}
