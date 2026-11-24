/**
 * Prototype persistence: browser localStorage.
 * Do not use this to store real customer data or secrets in production.
 * Production: replace with authenticated server-side persistence.
 */
import { CONFIG } from '../config.js';
import { makeId } from './utils.js';

let cache = null;
let journalStatus = 'local';
let journalError = '';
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
export async function syncReportsFromServer() {
  if(!hasServer())return false;
  try {
    const response=await fetch('/api/task-records',{cache:'no-store'});
    if(!response.ok)throw Error('HTTP '+response.status);
    const data=await response.json();
    if(!Array.isArray(data.records))throw Error('记录接口格式错误');
    const state=load();
    const remoteById=new Map(data.records.filter(r=>r?.id).map(r=>[r.id,r]));
    // Recover browser reports saved while the gateway was outdated or offline.
    // Do not upload older snapshots over a newer server-side record.
    const toUpload=new Map();
    for(const report of [...unsynced.values(),...state.reports]) {
      if(!report||!['analysis_preview','smarttoken_run'].includes(report.type)||
         typeof report.id!=='string'||!/^[A-Za-z0-9][\w.-]{0,127}$/.test(report.id)||
         typeof report.sessionId!=='string'||
         typeof report.request?.request_id!=='string'||
         !Number.isFinite(Date.parse(report.createdAt))||
         !Number.isFinite(Date.parse(report.updatedAt)))continue;
      const remote=remoteById.get(report.id);
      const pending=toUpload.get(report.id);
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
    let changed=false;
    for(const row of data.records){
      if(!row||!['analysis_preview','smarttoken_run'].includes(row.type)||!row.id)continue;
      const index=state.reports.findIndex(r=>r.id===row.id);
      if(index<0){state.reports.push(row);changed=true;}
      else if(Date.parse(row.updatedAt)>Date.parse(state.reports[index].updatedAt||'')){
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
    journalError=String(error?.message||'同步失败');
    notifyReports();
    return false;
  }
}

const clone = (value) => JSON.parse(JSON.stringify(value));

function persist() {
  try { localStorage.setItem(CONFIG.STORAGE_KEY, JSON.stringify(cache)); return true; }
  catch (err) {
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
  } catch (err) { console.warn('[SmartToken] Could not restore demo data.', err); }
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
  cache.workflows[sessionId]={
    ...old,...clone(patch), updatedAt:new Date().toISOString()
  };
  persist();
  return getWorkflow(sessionId);
}

export function invalidateStoreCache() { cache = null; }
