/** Local, authenticated SmartSpace task-report journal.
 * Browser snapshots are NOT provider-verified billing receipts. The formal
 * /runs/{id}/view endpoint remains the authority for actual usage.
 */
import {mkdir,readFile,rename,writeFile} from 'node:fs/promises';
import path from 'node:path';
import {randomUUID} from 'node:crypto';

const MAX_RECORD_BYTES=750_000;
const MAX_RECORDS=300;
export function createTaskRecordJournal(dir) {
  const directory=path.resolve(dir);
  const filename=path.join(directory,'task-records.json');
  let work=Promise.resolve();
  async function read() {
    try {
      const content=JSON.parse(await readFile(filename,'utf8'));
      if(!Array.isArray(content.records))throw Error('corrupt report journal');
      return content.records;
    } catch(error) {
      if(error.code==='ENOENT')return [];
      throw error;
    }
  }
  async function list() {
    await work;
    return read();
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
        Buffer.byteLength(json)>MAX_RECORD_BYTES) {
      const err=Error('invalid report snapshot');err.status=400;throw err;
    }
    const pending=work.then(async()=>{
      const records=await read();
      const old=records.findIndex(row=>row.id===record.id);
      const data={...record,journal_source:'browser_report_snapshot'};
      // Never replace a newer saved status with a delayed older request.
      if(old>=0 && Date.parse(records[old].updatedAt)>Date.parse(record.updatedAt))
        return records[old];
      if(old>=0)records.splice(old,1);
      records.unshift(data);
      records.sort((a,b)=>Date.parse(b.updatedAt)-Date.parse(a.updatedAt));
      records.length=Math.min(records.length,MAX_RECORDS);
      await mkdir(directory,{recursive:true,mode:0o700});
      const tmp=path.join(directory,'.task-records-'+randomUUID()+'.tmp');
      await writeFile(tmp,JSON.stringify({version:1,records}),{mode:0o600});
      await rename(tmp,filename);
      return data;
    });
    work=pending.then(()=>{},()=>{});
    return pending;
  }
  return {list,upsert};
}
