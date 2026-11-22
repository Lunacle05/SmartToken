/**
 * Prototype persistence: browser localStorage.
 * Do not use this to store real customer data or secrets in production.
 * Production: replace with authenticated server-side persistence.
 */
import { CONFIG } from '../config.js';
import { createFixtures } from '../data/fixtures.js';
import { makeId } from './utils.js';

let cache = null;
const clone = (value) => JSON.parse(JSON.stringify(value));

function persist() {
  try { localStorage.setItem(CONFIG.STORAGE_KEY, JSON.stringify(cache)); }
  catch (err) { console.warn('[SmartToken] localStorage unavailable; using in-memory data.', err); }
}
function load() {
  if (cache) return cache;
  try {
    const raw = localStorage.getItem(CONFIG.STORAGE_KEY);
    const parsed = JSON.parse(raw || 'null');
    if (parsed?.version === 1 && Array.isArray(parsed.sessions) && Array.isArray(parsed.reports)) {
      cache = parsed;
      cache.workflows = cache.workflows || {};
      return cache;
    }
  } catch (err) { console.warn('[SmartToken] Could not restore demo data.', err); }
  cache = { version: 1, ...createFixtures(), workflows: {} };
  persist();
  return cache;
}
export function getState() { return clone(load()); }
export function getSessions() { return clone(load().sessions); }
export function getReports() { return clone(load().reports); }
export function getSession(id) { const s = load().sessions.find((s) => s.id === id); return s ? clone(s) : null; }
export function getActiveSession() { return getSession(load().activeSessionId); }
export function getReport(id) { const r = load().reports.find((r) => r.id === id); return r ? clone(r) : null; }
export function getReportForSession(sessionId) {
  const r = load().reports.find((r) => r.sessionId === sessionId);
  return r ? clone(r) : null;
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
  const index = load().reports.findIndex(r => r.id === entry.id);
  if (index >= 0) cache.reports[index] = entry;
  else cache.reports.unshift(entry);
  persist();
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
