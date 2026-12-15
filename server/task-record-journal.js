/** Local, authenticated SmartSpace task-report journal.
 * Browser snapshots are NOT provider-verified billing receipts. The formal
 * /runs/{id}/view endpoint remains the authority for actual usage.
 */
import {mkdir,readFile,rename,writeFile,stat} from 'node:fs/promises';
import path from 'node:path';
import {randomUUID} from 'node:crypto';

// A bounded material request is copied into several existing report sections.
const MAX_RECORD_BYTES=8*1024*1024;
const MAX_CONVERSATION_BYTES=32*1024*1024;
const MAX_RECORDS=300;
export function createTaskRecordJournal(dir) {
  const directory=path.resolve(dir);
  const filename=path.join(directory,'task-records.json');
  let work=Promise.resolve();
  let cached=null;
  async function read() {
    try {
      const info=await stat(filename);
      const identity=info.mtimeMs+':'+info.size+':'+info.ino;
      if(cached?.identity===identity)return cached.records;
      const content=JSON.parse(await readFile(filename,'utf8'));
      if(!Array.isArray(content.records))throw Error('corrupt report journal');
      cached={identity,records:content.records};
      return content.records;
    } catch(error) {
      if(error.code==='ENOENT')return [];
      throw error;
    }
  }
  async function list({summary=false}={}) {
    await work;
    const records=await read();
    return summary?records.map(recordSummary):records;
  }
  async function get(id) {
    await work;
    return (await read()).find(record=>record.id===id)||null;
  }
  function upsert(record) {
    const json=JSON.stringify(record);
    if (!record || typeof record!=='object'||Array.isArray(record)||
        typeof record.id!=='string'||!/^[A-Za-z0-9][\w.-]{0,127}$/.test(record.id)||
        !['analysis_preview','smarttoken_run'].includes(record.type)||
        typeof record.sessionId!=='string'||!record.sessionId||
        typeof record.createdAt!=='string'||typeof record.updatedAt!=='string'||
        typeof record.request?.request_id!=='string'||
        !Number.isFinite(Date.parse(record.updatedAt))||
        Buffer.byteLength(json)>(record.report_purpose==='conversation'?MAX_CONVERSATION_BYTES:MAX_RECORD_BYTES)) {
      const err=Error('invalid report snapshot');err.status=400;throw err;
    }
    const pending=work.then(async()=>{
      const records=[...await read()];
      const old=records.findIndex(row=>row.id===record.id);
      const data={...record,journal_source:'browser_report_snapshot'};
      const sameRequest=old>=0&&records[old].request?.request_id===record.request.request_id;
      const terminal=status=>['ready','failed','cancelled'].includes(status);
      if(sameRequest&&terminal(records[old].request.status)&&record.request.status==='analyzing')return records[old];
      const advances=sameRequest&&records[old].request.status==='analyzing'&&terminal(record.request.status);
      // Never replace a newer saved status with a delayed older request.
      if(old>=0 && !advances && Date.parse(records[old].updatedAt)>Date.parse(record.updatedAt))
        return records[old];
      if(old>=0)records.splice(old,1);
      records.unshift(data);
      records.sort((a,b)=>Date.parse(b.updatedAt)-Date.parse(a.updatedAt));
      records.length=Math.min(records.length,MAX_RECORDS);
      await mkdir(directory,{recursive:true,mode:0o700});
      const tmp=path.join(directory,'.task-records-'+randomUUID()+'.tmp');
      await writeFile(tmp,JSON.stringify({version:1,records}),{mode:0o600});
      await rename(tmp,filename);
      cached=null;
      return data;
    });
    work=pending.then(()=>{},()=>{});
    return pending;
  }
  return {list,get,upsert};
}

function recordSummary(record) {
  const route=record.selection?.planned_route;
  return {id:record.id,sessionId:record.sessionId,type:record.type,source:record.source,
    report_purpose:record.report_purpose,turn_count:record.turn_count,
    chat_context:record.chat_context?.session?{session:{id:record.chat_context.session.id,
      title:record.chat_context.session.title,createdAt:record.chat_context.session.createdAt,
      updatedAt:record.chat_context.session.updatedAt}}:null,
    report_summary:true,createdAt:record.createdAt,updatedAt:record.updatedAt,
    title:record.title,task_prompt:String(record.task_prompt||'').slice(0,600),
    request:record.request,error:record.error,
    selection:{label:record.selection?.label,preference:record.selection?.preference,
      planned_route:route?{plan_type:route.plan_type,cost_basis:route.cost_basis,
        estimated_total_cost_usd:route.estimated_total_cost_usd,
        steps:(route.steps||[]).map(s=>({subtask_id:s.subtask_id,input_tokens_est:s.input_tokens_est,output_tokens_est:s.output_tokens_est}))}:null},
    run:record.run?{status:record.run.status,mode:record.run.mode,actual_usage_complete:record.run.actual_usage_complete}:null};
}
