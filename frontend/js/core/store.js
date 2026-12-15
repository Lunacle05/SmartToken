/**
 * Prototype persistence: browser localStorage.
 * Do not use this to store real customer data or secrets in production.
 * Production: replace with authenticated server-side persistence.
 */
import { CONFIG } from '../config.js';
import { makeId } from './utils.js';
import {browserStateProjection,restoreSessionShells,restoreSessionWorkflows,isConversationAnalysis} from './workflow-recovery.js';

let cache = null;
let journalStatus = 'local';
let journalError = '';
let localPersistenceError = '';
const unsynced = new Map();
let uploadQueue = Promise.resolve();
const hasServer = () => typeof window !== 'undefined' && typeof fetch === 'function' &&
    /^https?:$/.test(window.location?.protocol || '');
function notifyReports() {
  if (typeof window !== 'undefined' && typeof window.dispatchEvent === 'function' &&
      typeof CustomEvent !== 'undefined') window.dispatchEvent(new CustomEvent('smartspace:records'));
}
export function getJournalStatus() { return journalStatus; }
export function getJournalError() { return journalError; }
export function getLocalPersistenceError() { return localPersistenceError; }
async function upload(record) {
  const response = await fetch('/api/task-records',{
    method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(record)
  });
  if(!response.ok)throw Error('HTTP '+response.status);
  return response.json();
}
function scheduleUpload(report) {
  if(!hasServer())return;
  unsynced.set(report.id, report);
  uploadQueue=uploadQueue.catch(()=>{}).then(async()=>{
    const latest=unsynced.get(report.id);
    if(!latest)return;
    try {
      await upload(latest);
      if(unsynced.get(report.id)===latest)unsynced.delete(report.id);
      journalStatus='synced';journalError='';notifyReports();
    } catch(error) {
      journalStatus='unsynced';journalError=String(error?.message||'同步失败');notifyReports();
    }
  });
}
/** Navigation must wait until the full report is durable on the server. */
export async function flushReportUpload(reportId) {
  if(!hasServer())return;
  await uploadQueue;
  const latest=unsynced.get(reportId);
  if(latest){
    try{await upload(latest);if(unsynced.get(reportId)===latest)unsynced.delete(reportId);}
    catch(error){throw new Error('报告尚未保存，请稍后重试：'+(error.message||'同步失败'));}
  }
}
const syncing=new Map();
export function syncReportsFromServer(options={}) {
  const key=options.reportId|| (options.summaries?'summaries':'all');
  if(syncing.has(key))return syncing.get(key);
  const pending=syncReports(options).finally(()=>syncing.delete(key));
  syncing.set(key,pending);return pending;
}
async function syncReports({reportId=null,summaries=false}={}) {
  if(!hasServer())return false;
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),10000);
  try {
    const existing=reportId?getReport(reportId):null;
    const url=reportId?'/api/task-records/'+encodeURIComponent(reportId):'/api/task-records'+(summaries?'?summary=1':'');
    const response=await fetch(url,{cache:'no-store',signal:controller.signal,
      headers:existing&&!existing.report_summary?{'If-None-Match':JSON.stringify(existing.updatedAt)}:{}});
    if(response.status===304){journalStatus='synced';journalError='';return false;}
    if(reportId&&response.status===404){journalStatus='synced';journalError='';return false;}
    if(!response.ok)throw Error('HTTP '+response.status);
    const data=await response.json();
    if(reportId)data.records=data.record?[data.record]:[];
    if(!Array.isArray(data.records))throw Error('记录接口格式错误');
    const state=load();
    const remoteById=new Map(data.records.filter(r=>r?.id).map(r=>[r.id,r]));
    // Recover browser reports saved while the gateway was outdated or offline.
    // Do not upload older snapshots over a newer server-side record.
    const toUpload=new Map();
    for(const report of [...unsynced.values(),...state.reports]) {
      if(!report||report.report_summary||(reportId&&report.id!==reportId))continue;
      if(!report||!['analysis_preview','smarttoken_run'].includes(report.type)||
         typeof report.id!=='string'||!/^[A-Za-z0-9][\w.-]{0,127}$/.test(report.id)||
         typeof report.sessionId!=='string'||
         typeof report.request?.request_id!=='string'||
         !Number.isFinite(Date.parse(report.createdAt))||
         !Number.isFinite(Date.parse(report.updatedAt)))continue;
      const remote=remoteById.get(report.id);
      const pending=toUpload.get(report.id);
      if(remote&&report.request.status==='analyzing'&&['ready','failed','cancelled'].includes(remote.request?.status))continue;
      if((!remote||Date.parse(report.updatedAt)>Date.parse(remote.updatedAt))&&
         (!pending||Date.parse(report.updatedAt)>=Date.parse(pending.updatedAt))) {
        toUpload.set(report.id,report);
      }
    }
    for(const report of toUpload.values()) {
      await upload(report);
      remoteById.set(report.id,report);
      const queued=unsynced.get(report.id);
      if(queued&&Date.parse(queued.updatedAt)<=Date.parse(report.updatedAt))unsynced.delete(report.id);
    }
    let changed=restoreSessionShells(state,data.records);
    for(const row of data.records){
      if(!row||!['analysis_preview','smarttoken_run'].includes(row.type)||!row.id)continue;
      const index=state.reports.findIndex(r=>r.id===row.id);
      if(index<0){state.reports.push(row);changed=true;}
      else if(Date.parse(row.updatedAt)>Date.parse(state.reports[index].updatedAt||'')||
          (state.reports[index].report_summary&&!row.report_summary)||
          (state.reports[index].request?.status==='analyzing'&&['ready','failed','cancelled'].includes(row.request?.status))){
        state.reports[index]=row;changed=true;
      }
    }
    if(changed){
      state.reports.sort((a,b)=>Date.parse(b.updatedAt||b.createdAt)-Date.parse(a.updatedAt||a.createdAt));
      persist();notifyReports();
    }
    journalStatus='synced';journalError='';return changed;
  }catch(error){
    journalStatus='unsynced';
    journalError=error?.name==='AbortError'?'读取报告超时，请重试':String(error?.message||'同步失败');
    notifyReports();
    return false;
  }finally{clearTimeout(timer);}
}

const clone = (value) => JSON.parse(JSON.stringify(value));

function persist() {
  try {
    // Full routing evidence is recoverable from the authenticated report journal.
    // Keep the in-memory objects intact while saving only transcript and references.
    const snapshot=hasServer()?browserStateProjection(cache):cache;
    localStorage.setItem(CONFIG.STORAGE_KEY, JSON.stringify(snapshot));
    localPersistenceError='';return true;
  }
  catch (err) {
    localPersistenceError=String(err?.message||'无法保存对话');
    journalStatus='unsynced';
    console.warn('[SmartToken] localStorage unavailable; server journal required.', err);
    return false;
  }
}
function load() {
  if (cache) return cache;
  try {
    const raw = localStorage.getItem(CONFIG.STORAGE_KEY);
    const parsed = JSON.parse(raw || 'null');
    if (parsed?.version === 1 && Array.isArray(parsed.sessions) && Array.isArray(parsed.reports)) {
      cache = parsed;
      cache.workflows = cache.workflows || {};
      // Hide only the factory-seeded example from the operational history.
      // Never delete previously recorded user-generated reports.
      cache.reports = cache.reports.filter(r => !(r.id === 'demo-report-001' && r.source === 'example'));
      cache.sessions = cache.sessions.filter(s => !(s.id === 'demo-customer-service' &&
        s.messages?.every(m=>String(m.id).startsWith('demo-msg-'))));
      persist();
      return cache;
    }
  } catch (err) { console.warn('[SmartToken] Could not restore saved example data.', err); }
  cache = { version: 1, sessions: [], reports: [], activeSessionId: null, workflows: {} };
  persist();
  return cache;
}
export function getState() { return clone(load()); }
export function getSessions() { return clone(load().sessions); }
export function getReports() { return clone(load().reports.filter(r => r.source !== 'example')); }
export function getSession(id) { const s = load().sessions.find((s) => s.id === id); return s ? clone(s) : null; }
export function getActiveSession() { return getSession(load().activeSessionId); }
export function getReport(id) { const r = load().reports.find((r) => r.id === id); return r ? clone(r) : null; }
export function getReportForSession(sessionId) {
  const r = load().reports.filter(r => r.sessionId === sessionId && r.source!=='example')
    .sort((a,b)=>new Date(b.updatedAt||b.createdAt)-new Date(a.updatedAt||a.createdAt))[0];
  return r ? clone(r) : null;
}
export function getReportForRequest(requestId) {
  const r=load().reports.find(r=>r.request?.request_id===requestId ||
    r.request?.preview_request_id===requestId || r.run?.request_id===requestId);
  return r?clone(r):null;
}
export function setActiveSession(id) {
  if (load().sessions.some((s) => s.id === id)) { cache.activeSessionId = id; persist(); return true; }
  return false;
}
export function createSession() {
  const stamp = new Date().toISOString();
  const session = { id: makeId('chat'), title:'新对话', createdAt:stamp, updatedAt:stamp, messages:[] };
  load().sessions.unshift(session);
  cache.activeSessionId = session.id;
  persist();
  return clone(session);
}
export function appendMessage(sessionId, role, content) {
  const session = load().sessions.find((s) => s.id === sessionId);
  if (!session) throw new Error('对话已不存在');
  if (!['user','assistant'].includes(role)) throw new Error('不支持的消息角色');
  const message = { id:makeId('msg'), role, content:String(content), createdAt:new Date().toISOString() };
  session.messages.push(message);
  if (role === 'user' && session.messages.filter(m => m.role === 'user').length === 1) {
    session.title = String(content).replace(/\s+/g, ' ').slice(0, 26) || '新对话';
  }
  session.updatedAt = message.createdAt;
  cache.sessions.sort((a,b) => new Date(b.updatedAt) - new Date(a.updatedAt));
  persist();
  return clone(message);
}
export function upsertReport(report) {
  const entry = clone(report);
  entry.updatedAt = new Date().toISOString();
  const index = load().reports.findIndex(r => r.id === entry.id);
  if (index >= 0) cache.reports[index] = entry;
  else cache.reports.unshift(entry);
  persist();
  scheduleUpload(entry);
  notifyReports();
  return clone(entry);
}
export function removeReport(id) {
  load();
  cache.reports = cache.reports.filter(r => r.id !== id);
  persist();
}

/**
 * Integration draft state keyed by session ID.
 * shape: { promptId, originalPrompt, material, planBundle, predictions, execution }
 * Kept separate from chat messages to avoid polluting the conversation.
 */
export function getWorkflow(sessionId) {
  const entry=load().workflows?.[sessionId];
  return entry?clone(entry):null;
}
export function updateWorkflow(sessionId,patch) {
  if (!load().sessions.some(s=>s.id===sessionId))
    throw new Error('找不到该工作流所属的会话');
  const old=cache.workflows[sessionId] || {};
  const updatedAt=new Date().toISOString();
  const integrations=patch.integrations?Object.fromEntries(Object.entries(patch.integrations).map(([id,data])=>{
    const prior=old.integrations?.[id];
    const changed=JSON.stringify(data)!==JSON.stringify(prior);
    return [id,changed?{...data,updatedAt:data.updatedAt!==prior?.updatedAt&&data.updatedAt?data.updatedAt:updatedAt}:data];
  })):null;
  cache.workflows[sessionId]={
    ...old,...clone(patch),...(integrations?{integrations:clone(integrations)}:{}),updatedAt
  };
  persist();
  return getWorkflow(sessionId);
}

export function invalidateStoreCache() { cache = null; }

const hydrating=new Map();
export function hydrateChatSession(sessionId=null){
  const key=sessionId||'active';
  if(hydrating.has(key))return hydrating.get(key);
  const pending=hydrateSession(sessionId).finally(()=>hydrating.delete(key));
  hydrating.set(key,pending);return pending;
}
async function hydrateSession(requestedId){
  let changed=false;let hydratedReports=0;
  if(hasServer())changed=await syncReportsFromServer({summaries:true});
  const state=load();
  const sessionId=requestedId||state.activeSessionId||state.sessions[0]?.id||null;
  if(!sessionId||!state.sessions.some(session=>session.id===sessionId))
    return {sessionId,changed,hydratedReports,error:hasServer()&&journalStatus==='unsynced'?journalError:null};
  const failures=[];
  if(hasServer()&&journalStatus==='unsynced')failures.push(journalError);
  const reports=state.reports.filter(report=>report.sessionId===sessionId&&isConversationAnalysis(report));
  for(const report of reports){
    if(hasServer()&&report.report_summary){
      changed=(await syncReportsFromServer({reportId:report.id}))||changed;
      if(journalStatus==='unsynced')failures.push(journalError);
    }
    if(!getReport(report.id)?.report_summary)hydratedReports++;
    else failures.push('任务分析记录暂时无法恢复，请稍后重试：'+report.id);
  }
  changed=restoreSessionWorkflows(state,sessionId,state.reports.filter(report=>report.sessionId===sessionId))||changed;
  if(changed){persist();notifyReports();}
  return {sessionId,changed,hydratedReports,error:failures.filter(Boolean).join(' · ')||null};
}
