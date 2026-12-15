import {displayMaterialText} from './material-display.js';
import {materialProvenance} from './material-provenance.js';
import {reportPreviewFromAnalysis} from '../services/conversation-report.js';

const stampOf=value=>Number.isFinite(Date.parse(value))?Date.parse(value):0;
const text=value=>displayMaterialText(value).trim().replace(/\s+/g,' ');
const pick=(source,keys)=>Object.fromEntries(keys.filter(key=>source?.[key]!==undefined).map(key=>[key,source[key]]));
const sessionMetadata=session=>pick(session,['id','title','createdAt','updatedAt']);
const messageCopy=message=>({...pick(message,['id','role','createdAt']),content:displayMaterialText(message.content)});

/** Browser storage contains transcript and references; evidence stays in the journal. */
export function reportStorageSummary(report){
 const route=report.selection?.planned_route;
 const context=report.chat_context;
 return {...pick(report,['id','sessionId','type','source','report_purpose','createdAt','updatedAt','title','error']),
  report_summary:true,task_prompt:displayMaterialText(report.task_prompt).slice(0,600),
  request:pick(report.request,['request_id','preview_request_id','status','mode','planning_only','data_mode','planning_model_count','callable_model_count']),
  selection:{...pick(report.selection,['label','preference','selection_mode','structure_choice']),
   planned_route:route?{...pick(route,['plan_type','cost_basis','estimated_total_cost_usd']),
    steps:(route.steps||[]).map(step=>pick(step,['subtask_id','input_tokens_est','output_tokens_est']))}:null},
  ...(report.run?{run:pick(report.run,['status','mode','actual_usage_complete'])}:{}),
  ...(context?.session?{chat_context:{session:sessionMetadata(context.session),assistant_message_id:context.assistant_message_id}}:{})};
}

export function browserStateProjection(state){
 const workflows=Object.fromEntries(Object.entries(state.workflows||{}).map(([id,workflow])=>[id,{
  ...pick(workflow,['updatedAt','conversationReportId','conversationReportCreatedAt']),
  integrations:Object.fromEntries(Object.entries(workflow.integrations||{}).map(([messageId,data])=>[messageId,{
   ...pick(data,['reportId','reportCreatedAt','finalReportId','finalReportCreatedAt','selectedPreference','selectedTopology','selectionMode','error']),
   updatedAt:data.updatedAt||workflow.updatedAt,
   request:{...pick(data.request,['schema_version','request_id']),original_prompt:displayMaterialText(data.request?.original_prompt),
    constraints:pick(data.request?.constraints,['budget_usd','quality_priority','max_subtasks','allow_split'])},
   materials:materialProvenance(data.materials),
   runs:Object.fromEntries(Object.entries(data.runs||{}).map(([preference,run])=>[preference,{
    ...pick(run,['reportId','reportCreatedAt','stage','error']),request:pick(run.request,['request_id'])}]))
  }]))
 }]));
 return {version:state.version,activeSessionId:state.activeSessionId,
  sessions:state.sessions.map(session=>({...sessionMetadata(session),messages:(session.messages||[]).map(messageCopy)})),
  reports:state.reports.map(reportStorageSummary),workflows};
}

/** Summary metadata can restore sidebar shells without downloading other sessions. */
export function restoreSessionShells(state,reports){
 let changed=false;
 for(const report of reports){
  const id=report.sessionId;if(!id||report.source==='example')continue;
  if(state.sessions.some(session=>session.id===id))continue;
  const metadata=report.chat_context?.session;
  state.sessions.push({id,title:metadata?.title||report.scenario||report.title||'恢复的对话',
   createdAt:metadata?.createdAt||report.createdAt,updatedAt:metadata?.updatedAt||report.updatedAt||report.createdAt,messages:[]});
  changed=true;
 }
 return changed;
}

export function isConversationAnalysis(report){
 return report?.type==='analysis_preview'&&report.report_purpose!=='final_plan'&&report.report_purpose!=='conversation'&&
  report.source!=='smarttoken_final_plan'&&report.source!=='example';
}

function mergeTranscript(session,report){
 const remote=report.chat_context?.session;
 if(!Array.isArray(remote?.messages))return;
 const known=new Set(session.messages.map(message=>message.id));
 for(const message of remote.messages){
  if(!message?.id||!['user','assistant'].includes(message.role)||known.has(message.id))continue;
  session.messages.push(messageCopy(message));known.add(message.id);
 }
 // The original timestamps preserve turn order when several receipts hold prefixes.
 session.messages.sort((a,b)=>stampOf(a.createdAt)-stampOf(b.createdAt));
 if(remote.title)session.title=remote.title;
 if(remote.createdAt)session.createdAt=remote.createdAt;
 if(stampOf(remote.updatedAt)>stampOf(session.updatedAt))session.updatedAt=remote.updatedAt;
}

function findAssistant(session,report,integrations,status){
 const explicit=report.chat_context?.assistant_message_id;
 if(explicit&&session.messages.some(message=>message.id===explicit&&message.role==='assistant'))return explicit;
 const linked=Object.entries(integrations).find(([,data])=>data.reportId===report.id||data.request?.request_id===report.request?.request_id);
 if(linked&&session.messages.some(message=>message.id===linked[0]&&message.role==='assistant'))return linked[0];
 const claimed=new Set(Object.keys(integrations));
 const prompt=text(report.task_prompt);
 const users=session.messages.map((message,index)=>({message,index})).filter(({message})=>message.role==='user'&&text(message.content)===prompt);
 users.sort((a,b)=>Math.abs(stampOf(a.message.createdAt)-stampOf(report.createdAt))-Math.abs(stampOf(b.message.createdAt)-stampOf(report.createdAt)));
 for(const {index} of users){
  for(let next=index+1;next<session.messages.length&&session.messages[next].role!=='user';next++){
   const message=session.messages[next];if(message.role==='assistant'&&!claimed.has(message.id))return message.id;
  }
 }
 // No submitted message survives: create stable IDs, never a fresh UUID per reload.
 const userId='recovered-user-'+report.id,assistantId=explicit||'recovered-assistant-'+report.id;
 if(!users.length&&!session.messages.some(message=>message.id===userId))session.messages.push({
  id:userId,role:'user',content:displayMaterialText(report.task_prompt),createdAt:report.createdAt});
 if(!session.messages.some(message=>message.id===assistantId))session.messages.push({
  id:assistantId,role:'assistant',content:status==='ready'
   ?'任务规划完成。请选择策略并查看规划报告。'
   :status==='analyzing'?'任务分析尚未完成。':'分析未完成：'+(report.error||status||'请查看记录'),
  createdAt:report.updatedAt||report.createdAt});
 return assistantId;
}

/** Recover every analysis turn using immutable request and message identities. */
export function restoreSessionWorkflows(state,sessionId,reports){
 const session=state.sessions.find(session=>session.id===sessionId);if(!session)return false;
 const old=JSON.stringify({session,workflow:state.workflows[sessionId]});
 const workflow=state.workflows[sessionId]||{};const integrations={...workflow.integrations};
 const ordered=reports.filter(isConversationAnalysis).filter(report=>!report.report_summary)
  .sort((a,b)=>stampOf(a.createdAt)-stampOf(b.createdAt));
 for(const report of ordered)mergeTranscript(session,report);
 for(const report of ordered){
  const preview=reportPreviewFromAnalysis(report);
  const messageId=findAssistant(session,report,integrations,preview.status),previous=integrations[messageId]||{};
  const localNewer=stampOf(previous.updatedAt||workflow.updatedAt)>=stampOf(report.updatedAt);
  const preference=localNewer&&previous.selectedPreference?previous.selectedPreference:report.selection?.preference||'quality_first';
  const mode=report.selection?.selection_mode==='manual_structure_preview'?'structure':report.selection?.selection_mode||'strategy';
  const request={schema_version:'1.0',request_id:report.request.request_id,original_prompt:displayMaterialText(report.task_prompt),
   constraints:{budget_usd:null,quality_priority:preference,max_subtasks:null,allow_split:true},
   generation:{temperature:0.2,max_output_tokens:null}};
  const ready=preview.status==='ready';
  integrations[messageId]={...previous,request,reportId:report.id,reportCreatedAt:report.createdAt,
   selectedPreference:preference,selectedTopology:localNewer&&previous.selectedTopology?previous.selectedTopology:report.selection?.structure_choice||'auto',
   selectionMode:localNewer&&previous.selectionMode?previous.selectionMode:mode,
   updatedAt:localNewer?(previous.updatedAt||workflow.updatedAt):report.updatedAt,
   materials:materialProvenance(report.materials),runs:previous.runs||{},
   ...(ready?{preview,error:null}:{preview:null,error:report.error||preview.status})};
 }
 state.workflows[sessionId]={...workflow,integrations};
 return old!==JSON.stringify({session,workflow:state.workflows[sessionId]});
}
