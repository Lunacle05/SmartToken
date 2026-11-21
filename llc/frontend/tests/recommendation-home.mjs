// Browser regression: plan-only home must submit recommendations, never chat.
// PLAYWRIGHT_MODULE may point to a locally installed playwright entry point.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath,pathToFileURL} from 'node:url';

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE
  ?pathToFileURL(process.env.PLAYWRIGHT_MODULE).href:'playwright');
const seen=[];
const view={routing_view_version:'1.0',data_mode:'recommendation_forecast',objective:'total_tokens',
  reference_model_count:5,execution_supported:false,actual_total_tokens:null,missing_routes:0,
  routes:[{rank:1,label:'节省 Token 推荐',plan_type:'direct',estimated_total_tokens:277,
    estimated_total_cost_usd:0.001,overhead_cost_est_usd:0,quality_evidence_status:'configured',
    steps:[{subtask_id:'DIRECT',model_id:'reference-model',provider:'historical',
      function:'Return the median.',dimensions:['coding'],depends_on:[],input_tokens_est:49,
      output_tokens_est:228,base_task_cost_est_usd:0.001,context_cost_est_usd:0,quality_evidence:[]}]}],
  notes:[],rejections:[]};
const upstream=createServer(async(req,res)=>{
  const chunks=[];for await(const chunk of req)chunks.push(chunk);
  seen.push({path:req.url,body:JSON.parse(Buffer.concat(chunks).toString())});
  res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify(view));
});
upstream.listen(0,'127.0.0.1');await once(upstream,'listening');
const holder=createServer();holder.listen(0,'127.0.0.1');await once(holder,'listening');
const port=holder.address().port;await new Promise(resolve=>holder.close(resolve));
const app=spawn(process.execPath,[fileURLToPath(new URL('../../llm/server/index.js',import.meta.url))],{
  env:{...process.env,HOST:'127.0.0.1',PORT:String(port),SMARTTOKEN_PLAN_ONLY:'1',
    LLM_MODEL:'',SMARTSPACE_ACCESS_PASSWORD:'browser-test',
    SYH_RECOMMENDATION_SERVICE_URL:`http://127.0.0.1:${upstream.address().port}/api/v1/recommendations`},
  stdio:['ignore','pipe','pipe']});
let stderr='';app.stderr.on('data',chunk=>stderr+=chunk);
let browser;
try{
  const headers={Authorization:'Basic '+Buffer.from('smartspace:browser-test').toString('base64')};
  let ready=false;
  for(let i=0;i<50;i++){
    try{if((await fetch(`http://127.0.0.1:${port}/`,{headers})).ok){ready=true;break;}}catch{}
    await new Promise(resolve=>setTimeout(resolve,100));
  }
  assert.ok(ready,stderr);
  browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
  const context=await browser.newContext({httpCredentials:{username:'smartspace',password:'browser-test'},viewport:{width:1440,height:1000}});
  const page=await context.newPage();page.setDefaultTimeout(5000);
  const posts=[],errors=[];
  page.on('request',r=>{if(r.method()==='POST')posts.push(new URL(r.url()).pathname);});
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(`http://127.0.0.1:${port}/`);
  await page.locator('#original-prompt').waitFor({state:'visible'});
  assert.equal(await page.locator('#chat-input, #generate-report, #run-plan').count(),0);
  assert.equal(await page.locator('#route-mode option').count(),1);
  assert.doesNotMatch(await page.locator('body').innerText(),/已连接本地 Qwen3/);
  const prompt='Write a Python function to return the median of a list of numbers.';
  await page.locator('#original-prompt').fill(prompt);
  await page.locator('#route-allow-split').uncheck();
  const fileText='value\n1\n3\n5\n';
  await page.locator('#route-files').setInputFiles({name:'numbers.csv',mimeType:'text/csv',buffer:Buffer.from(fileText)});
  await page.locator('#route-preview').click();
  await page.locator('.route-card').waitFor();
  assert.deepEqual(posts,['/api/v1/recommendations']);
  assert.equal(seen[0].body.original_prompt,prompt);
  assert.equal(seen[0].body.constraints.allow_split,false);
  assert.equal(Buffer.from(seen[0].body.attachments[0].content_base64,'base64').toString(),fileText);
  assert.match(await page.locator('#route-output').innerText(),/完整预计 Token 277/);
  assert.match(await page.locator('#route-output').innerText(),/实际 Token 未知/);
  if(process.env.SCREENSHOT_PATH)await page.screenshot({path:process.env.SCREENSHOT_PATH,fullPage:true});
  await page.locator('#original-prompt').fill('Changed task');
  assert.equal(await page.locator('.route-card').count(),0,'Changed inputs invalidate earlier predictions');
  await page.locator('#original-prompt').press('Enter');
  await page.locator('.route-card').waitFor();
  assert.deepEqual(posts,['/api/v1/recommendations','/api/v1/recommendations']);
  assert.equal(seen[1].body.original_prompt,'Changed task');
  for(const path of ['/index.html','/pipeline.html']){
    await page.goto(`http://127.0.0.1:${port}${path}`);
    await page.locator('#original-prompt').waitFor({state:'visible'});
    assert.equal(await page.locator('#chat-input, #run-plan').count(),0);
  }
  // A link from an old chat must retain the user's most recent task text.
  const sessionId=await page.evaluate(async()=>{
    const {createSession,appendMessage}=await import('/js/core/store.js');
    const session=createSession();
    appendMessage(session.id,'user','Retain this task from the old chat');
    appendMessage(session.id,'assistant','An old assistant response is not a new task');
    return session.id;
  });
  await page.goto(`http://127.0.0.1:${port}/index.html?chat=${encodeURIComponent(sessionId)}`);
  await page.locator('#original-prompt').waitFor({state:'visible'});
  assert.equal(await page.locator('#original-prompt').inputValue(),'Retain this task from the old chat');
  assert.deepEqual(errors,[]);
  await context.close();
  console.log('Browser home, legacy links, real file bytes, button/Enter submission and stale-result invalidation passed.');
}finally{
  if(browser)await browser.close();
  if(app.exitCode===null&&app.signalCode===null){const done=once(app,'exit');app.kill();await done;}
  await new Promise(resolve=>upstream.close(resolve));
}
