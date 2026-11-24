import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const auth={'Authorization':'Basic '+Buffer.from('smartspace:test-secret').toString('base64')};
const listen=(server)=>new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const close=(server)=>new Promise(resolve=>server.close(resolve));
const requests=[];
const modelServer=createServer(async(req,res)=>{
  const parts=[];
  for await(const part of req) parts.push(part);
  const body=JSON.parse(Buffer.concat(parts).toString('utf8'));
  requests.push({path:req.url,auth:req.headers.authorization,body});
  const content=body.response_format
    ?JSON.stringify({summary:'本地模型报告',recommendations:[]})
    :'本地模型回复';
  res.writeHead(200,{'Content-Type':'application/json'});
  res.end(JSON.stringify({choices:[{message:{content}}],usage:{prompt_tokens:17,completion_tokens:5}}));
});
await listen(modelServer);

const portHolder=createServer();
await listen(portHolder);
const appPort=portHolder.address().port;
await close(portHolder);
const app=spawn(process.execPath,[path.resolve(root,'../llm/server/index.js')],{
  cwd:root,
  env:{...process.env,
    HOST:'127.0.0.1',PORT:String(appPort),
    LLM_API_URL:`http://127.0.0.1:${modelServer.address().port}/v1/chat/completions`,
    LLM_MODEL:'qwen3:8b',LLM_API_KEY:'',SMARTSPACE_ACCESS_PASSWORD:'test-secret',
    LLM_TEMPERATURE:'0.4',LLM_CHAT_MAX_TOKENS:'256',
    LLM_REPORT_MAX_TOKENS:'512',LLM_EXECUTION_MAX_TOKENS:'768'},
  stdio:['ignore','pipe','pipe']
});
let stderr='';
app.stderr.on('data',chunk=>{stderr+=chunk.toString();});

try {
  let ready=false;
  for(let attempt=0;attempt<50;attempt++) {
    try {
      const probe=await fetch(`http://127.0.0.1:${appPort}/`,{headers:auth});
      if(probe.ok) {ready=true;break;}
    } catch {}
    await new Promise(resolve=>setTimeout(resolve,100));
  }
  assert.ok(ready,`SmartSpace backend did not start: ${stderr}`);
  const deniedPage=await fetch(`http://127.0.0.1:${appPort}/`);
  assert.equal(deniedPage.status,401);
  assert.match(deniedPage.headers.get('www-authenticate'),/Basic realm="SmartToken"/);
  const denied=await fetch(`http://127.0.0.1:${appPort}/api/chat`,{
    method:'POST',headers:{'Content-Type':'application/json'},body:'{}'
  });
  assert.equal(denied.status,401);

  const chat=await fetch(`http://127.0.0.1:${appPort}/api/chat`,{
    method:'POST',headers:{'Content-Type':'application/json',...auth},
    body:JSON.stringify({messages:[{role:'user',content:'你好'}]})
  });
  assert.equal(chat.status,200);
  assert.equal((await chat.json()).reply,'本地模型回复');
  assert.equal(requests[0].path,'/v1/chat/completions');
  assert.equal(requests[0].body.model,'qwen3:8b');
  assert.equal(requests[0].auth,undefined);
  assert.equal(requests[0].body.temperature,0.4);
  assert.equal(requests[0].body.max_tokens,256);

  const report=await fetch(`http://127.0.0.1:${appPort}/api/reports/generate`,{
    method:'POST',headers:{'Content-Type':'application/json',...auth},
    body:JSON.stringify({messages:[{role:'user',content:'分析这段对话'}]})
  });
  assert.equal(report.status,200);
  assert.equal((await report.json()).report.summary,'本地模型报告');
  assert.equal(requests[1].body.response_format.type,'json_object');
  assert.equal(requests[1].body.max_tokens,512);

  const pool=await fetch(`http://127.0.0.1:${appPort}/api/model-pool`,{headers:auth});
  assert.equal(pool.status,200);
  assert.equal((await pool.json()).models[0].model_id,'qwen3:8b');

  const bundle=JSON.parse(await readFile(new URL('../samples/task_plans.json',import.meta.url),'utf8'));
  const start=await fetch(`http://127.0.0.1:${appPort}/api/executions`,{
    method:'POST',headers:{'Content-Type':'application/json',...auth},
    body:JSON.stringify({task_plans:bundle})
  });
  assert.equal(start.status,202);
  const started=await start.json();
  assert.ok(started.run_id);
  let run;
  for(let attempt=0;attempt<30;attempt++) {
    const current=await fetch(`http://127.0.0.1:${appPort}/api/executions/${started.run_id}`,{headers:auth});
    assert.equal(current.status,200);
    run=await current.json();
    if(run.status==='completed')break;
    await new Promise(resolve=>setTimeout(resolve,20));
  }
  assert.equal(run.status,'completed');
  assert.equal(run.steps[0].actual_input_tokens,17);
  assert.equal(run.steps[1].actual_output_tokens,5);
  assert.equal(requests[2].body.max_tokens,768);
  assert.match(requests[3].body.messages.at(-1).content,/本地模型回复/);
  console.log('Ollama-compatible backend chat, report and execution routes passed.');
} finally {
  app.kill();
  await close(modelServer);
}
