/* Reopenable report records, guarded by the same local SmartSpace password. */
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath} from 'node:url';
import {createTaskRecordJournal} from '../../llm/server/task-record-journal.js';

const dir=await mkdtemp(path.join(tmpdir(),'smartspace-journal-test-'));
const record=(status,updatedAt='2026-11-23T12:00:00.000Z')=>({
 id:'rep-order-demo',type:'analysis_preview',source:'smarttoken_preview',sessionId:'chat-order-demo',
 createdAt:'2026-11-23T11:00:00.000Z',updatedAt,task_prompt:'先整理订单数据，再分别计算增长率、分析用户反馈，最后生成报告',
 title:'订单分析',request:{request_id:'order-request-001',status},
 routes:[],metrics:{baselineTokens:null,optimizedTokens:null}});
let app;
try {
 const journal=createTaskRecordJournal(dir);
 const pending=record('analyzing');
 await journal.upsert(pending);
 const finished=record('ready','2026-11-23T12:01:00.000Z');
 await journal.upsert(finished);
 await journal.upsert(pending); // Older client update must not undo a newer success.
 assert.equal((await journal.list()).length,1);
 assert.equal((await journal.list())[0].request.status,'ready');
 assert.equal((await createTaskRecordJournal(dir).list())[0].task_prompt,finished.task_prompt);
 assert.throws(()=>journal.upsert({...finished,id:'../bad'}),/invalid report snapshot/);

 const hold=createServer();hold.listen(0,'127.0.0.1');await once(hold,'listening');
 const port=hold.address().port;await new Promise(resolve=>hold.close(resolve));
 app=spawn(process.execPath,[fileURLToPath(new URL('../../llm/server/index.js',import.meta.url))],{
   env:{...process.env,HOST:'127.0.0.1',PORT:String(port),LLM_MODEL:'',
    SMARTSPACE_ACCESS_PASSWORD:'journal-test',SMARTTOKEN_PLAN_ONLY:'0',SMARTSPACE_RECORD_DIR:dir},
   stdio:['ignore','pipe','pipe']});
 let stderr='';app.stderr.on('data',chunk=>stderr+=chunk);
 const base=`http://127.0.0.1:${port}`;
 const auth={Authorization:'Basic '+Buffer.from('smartspace:journal-test').toString('base64')};
 let ready=false;
 for(let i=0;i<60;i++){
   try {const r=await fetch(base+'/api/task-records',{headers:auth});if(r.ok){ready=true;break;}}catch{}
   await new Promise(resolve=>setTimeout(resolve,75));
 }
 assert.ok(ready,stderr);
 assert.equal((await fetch(base+'/api/task-records')).status,401);
 const gatewayInfo=await (await fetch(base+'/api/integration/status',{headers:auth})).json();
 assert.equal(gatewayInfo.gateway_build,'unified-v5.5-plan');
 assert.equal(gatewayInfo.task_record_journal_api,'v1');
 const loaded=await (await fetch(base+'/api/task-records',{headers:auth})).json();
 assert.equal(loaded.records.length,1);
 assert.equal(loaded.records[0].request.status,'ready');
 const run={...finished,id:'rep-order-executed',type:'smarttoken_run',source:'smarttoken_run',
  request:{request_id:'order-execute-001',status:'preparing'},
  run:{request_id:'order-execute-001',status:'preparing',mode:'pending'},
  updatedAt:'2026-11-23T12:02:00.000Z'};
 let resp=await fetch(base+'/api/task-records',{method:'PUT',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify(run)});
 assert.equal(resp.status,200);
 const done={...run,run:{request_id:'order-execute-001',status:'completed',mode:'course_mock',actual_usage_complete:false},
  updatedAt:'2026-11-23T12:03:00.000Z'};
 resp=await fetch(base+'/api/task-records',{method:'PUT',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify(done)});
 assert.equal(resp.status,200);
 const list=(await (await fetch(base+'/api/task-records',{headers:auth})).json()).records;
 assert.equal(list.length,2);
 assert.equal(list.find(row=>row.id==='rep-order-executed').run.status,'completed');
 const bad=await fetch(base+'/api/task-records',{method:'PUT',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify({...run,id:'../../unsafe'})});
 assert.equal(bad.status,400);
 for(const page of ['/pipeline.html','/recommendations.html','/real.html']){
   const res=await fetch(base+page,{headers:auth,redirect:'manual'});
   assert.equal(res.status,302,page);
   assert.equal(res.headers.get('location'),'/index.html');
 }
 console.log('Persistent, authenticated task journal: pending -> completed, reload, stale protection, legacy redirects passed.');
} finally {
 if(app&&app.exitCode===null&&app.signalCode===null){const done=once(app,'exit');app.kill();await done;}
 await rm(dir,{recursive:true,force:true});
}
