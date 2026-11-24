/* Regression: after a 405 gateway, browser-local records are replayed when V5.1 is live. */
import assert from 'node:assert/strict';
import {getReports,getJournalStatus,getJournalError,syncReportsFromServer,invalidateStoreCache} from '../js/core/store.js';
const local=new Map();
globalThis.localStorage={getItem:k=>local.get(k)||null,setItem:(k,v)=>local.set(k,String(v))};
globalThis.CustomEvent=class{constructor(type){this.type=type;}};
globalThis.window={location:{protocol:'http:'},dispatchEvent(){}};
const report={
 id:'report-test-405',type:'analysis_preview',sessionId:'chat-test-405',
 createdAt:'2026-11-23T01:00:00Z',updatedAt:'2026-11-23T01:01:00Z',
 task_prompt:'先整理订单数据，再计算增长率',
 request:{request_id:'test-405',status:'ready'}
};
local.set('smartspace-web-starter-v1',JSON.stringify({version:1,sessions:[],reports:[report],activeSessionId:null,workflows:{}}));
let gatewayOld=true;
let puts=0;
let remote=[];
globalThis.fetch=async (url,options={})=>{
 assert.equal(url,'/api/task-records');
 if(gatewayOld)return {ok:false,status:405,json:async()=>({error:'Method not allowed'})};
 if(options.method==='PUT'){
   puts++;
   const value=JSON.parse(options.body);
   remote=remote.filter(r=>r.id!==value.id);
   remote.push(value);
   return {ok:true,status:200,json:async()=>({id:value.id,updatedAt:value.updatedAt})};
 }
 return {ok:true,status:200,json:async()=>({records:remote.map(r=>({...r}))})};
};
assert.equal(await syncReportsFromServer(),false);
assert.equal(getJournalStatus(),'unsynced');
assert.match(getJournalError(),/HTTP 405/);
assert.equal(getReports().length,1,'original browser report survives 405');
gatewayOld=false;
assert.equal(await syncReportsFromServer(),false,'new remote record is re-uploaded; no remote-to-local change');
assert.equal(puts,1);
assert.equal(remote.length,1);
assert.equal(remote[0].task_prompt,report.task_prompt);
assert.equal(getJournalStatus(),'synced');
assert.equal(getJournalError(),'');
await syncReportsFromServer();
assert.equal(puts,1,'does not reupload on every poll');
remote=[{...remote[0],updatedAt:'2026-11-23T01:02:00Z',request:{...report.request,status:'completed'}}];
assert.equal(await syncReportsFromServer(),true);
assert.equal(puts,1,'older local record does not overwrite the newer server record');
assert.equal(getReports()[0].request.status,'completed');
invalidateStoreCache();
assert.equal(getReports()[0].request.status,'completed','saved state survives reload');
console.log('PASS: 405 local data recover, replay to V5.1, no duplicate upload, preserve newer server version');
