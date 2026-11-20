import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath} from 'node:url';
import {renderRoutesHtml} from '../js/components/route-workbench.js';

const view={routing_view_version:'1.0',callable_model_count:1,missing_routes:2,notes:[],rejections:[],routes:[{
  rank:1,label:'最低预计费用',plan_type:'direct',estimated_total_cost_usd:0,overhead_cost_est_usd:0,
  quality_evidence_status:'incomplete',steps:[{subtask_id:'DIRECT',model_id:'qwen3-8b',provider:'local',
    function:'<img src=x onerror=alert(1)>',dimensions:['coding','math'],depends_on:[],
    input_tokens_est:49,output_tokens_est:228,base_task_cost_est_usd:0,context_cost_est_usd:0,
    quality_evidence:[{dimension:'coding',score:0.6164,minimum:null,source:'dataset-train'}]}]}]};
const html=renderRoutesHtml(view);
assert.match(html,/qwen3-8b/);
assert.match(html,/编程/);
assert.match(html,/数学/);
assert.match(html,/缺少 2 条/);
assert.match(html,/&lt;img/);
assert.doesNotMatch(html,/<img/);
assert.match(html,/\$0\.00000000/);
assert.match(html,/本次回答正确性待验证/);
assert.match(renderRoutesHtml({...view,candidate_rejections:[{reason_code:'QUALITY_UNKNOWN'}]}),/候选筛选受阻/);
const profiles={...view,data_mode:'offline_replay',offline_model_count:5,
  recommendations:[{preference:'cost_first',label:'省钱推荐',route:{...view.routes[0],estimated_quality:.8,quality_per_usd:null,efficiency_status:'zero_cost_positive_quality'}},
    {preference:'balanced',label:'均衡推荐',same_as:'cost_first',route:{...view.routes[0],estimated_quality:.8,quality_per_usd:null,efficiency_status:'zero_cost_positive_quality'}},
    {preference:'quality_first',label:'质量推荐',route:null}]};
assert.match(renderRoutesHtml(profiles),/均衡推荐/);
assert.match(renderRoutesHtml(profiles),/选中同一路径/);
assert.match(renderRoutesHtml(profiles),/零 API 调用/);
assert.match(renderRoutesHtml(profiles),/零增量费用/);

const seen=[];
const upstream=createServer(async(req,res)=>{
  if(req.method==='GET'){res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({mode:'offline',execution_supported:false,samples:[]}));return;}
  const chunks=[];
  for await(const chunk of req)chunks.push(chunk);
  const body=JSON.parse(Buffer.concat(chunks).toString());
  seen.push({body,auth:req.headers.authorization});
  const blocked=body.original_prompt==='review';
  res.writeHead(blocked?422:200,{'Content-Type':'application/json'});
  res.end(JSON.stringify(blocked?{error:{code:'REVIEW_REQUIRED',message:'ML plan needs review'}}:view));
});
upstream.listen(0,'127.0.0.1');await once(upstream,'listening');
const holder=createServer();holder.listen(0,'127.0.0.1');await once(holder,'listening');
const port=holder.address().port;await new Promise(resolve=>holder.close(resolve));
const auth={Authorization:'Basic '+Buffer.from('smartspace:route-test').toString('base64')};
const app=spawn(process.execPath,[fileURLToPath(new URL('../../llm/server/index.js',import.meta.url))],{
  env:{...process.env,HOST:'127.0.0.1',PORT:String(port),LLM_MODEL:'',SMARTSPACE_ACCESS_PASSWORD:'route-test',
    SMARTTOKEN_API_KEY:'test-backend-key',SYH_OFFLINE_SERVICE_BASE_URL:`http://127.0.0.1:${upstream.address().port}`,SYH_ROUTES_SERVICE_URL:`http://127.0.0.1:${upstream.address().port}/api/v1/routes`},
  stdio:['ignore','pipe','pipe']});
let stderr='';app.stderr.on('data',chunk=>stderr+=chunk);
try{
  let ready=false;
  for(let i=0;i<50;i++){
    try{if((await fetch(`http://127.0.0.1:${port}/pipeline.html`,{headers:auth})).ok){ready=true;break;}}catch{}
    await new Promise(resolve=>setTimeout(resolve,100));
  }
  assert.ok(ready,stderr);
  const endpoint=`http://127.0.0.1:${port}/api/v1/routes`;
  assert.equal((await fetch(endpoint,{method:'POST',body:'{}'})).status,401);
  assert.equal(seen.length,0);
  const request={schema_version:'1.0',request_id:'routes-1',original_prompt:'code',
    constraints:{budget_usd:0.05,quality_priority:'cost_first',max_subtasks:4,allow_split:true},
    generation:{temperature:0,max_output_tokens:512}};
  const response=await fetch(endpoint,{method:'POST',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify(request)});
  assert.equal(response.status,200);assert.deepEqual(await response.json(),view);
  assert.deepEqual(seen[0].body,request);
  assert.equal(seen[0].auth,'Bearer test-backend-key');
  const blocked=await fetch(endpoint,{method:'POST',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify({...request,original_prompt:'review'})});
  assert.equal(blocked.status,422);
  assert.equal((await blocked.json()).error.code,'REVIEW_REQUIRED');
  const catalog=await fetch(`http://127.0.0.1:${port}/api/v1/offline/catalog`,{headers:auth});
  assert.equal(catalog.status,200);assert.equal((await catalog.json()).execution_supported,false);
  const offline=await fetch(`http://127.0.0.1:${port}/api/v1/offline/routes`,{method:'POST',headers:{...auth,'Content-Type':'application/json'},body:JSON.stringify(request)});
  assert.equal(offline.status,200);assert.deepEqual(await offline.json(),view);
  console.log('Route cards, HTML escaping, authentication, exact RunRequest proxy and review rejection passed.');
}finally{
  if(app.exitCode===null&&app.signalCode===null){const done=once(app,'exit');app.kill();await done;}
  await new Promise(resolve=>upstream.close(resolve));
}
