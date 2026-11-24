// Browser contract: usable forecasts survive strict quality and planning abstentions.
import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {bookForecast,reviewForecast,materialForecast} from './fixtures/general-forecast.mjs';

const {chromium}=await import(process.env.PLAYWRIGHT_MODULE?pathToFileURL(process.env.PLAYWRIGHT_MODULE).href:'playwright');
let result=bookForecast(),status=200;
const requests=[];
const upstream=createServer(async(req,res)=>{
  const chunks=[];for await(const chunk of req)chunks.push(chunk);
  requests.push({path:req.url,body:JSON.parse(Buffer.concat(chunks).toString())});
  res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(result));
});
upstream.listen(0,'127.0.0.1');await once(upstream,'listening');
const holder=createServer();holder.listen(0,'127.0.0.1');await once(holder,'listening');
const port=holder.address().port;await new Promise(resolve=>holder.close(resolve));
const app=spawn(process.execPath,[fileURLToPath(new URL('../../llm/server/index.js',import.meta.url))],{
  env:{...process.env,HOST:'127.0.0.1',PORT:String(port),SMARTTOKEN_PLAN_ONLY:'1',LLM_MODEL:'',
    SMARTSPACE_ACCESS_PASSWORD:'forecast-test',SYH_RECOMMENDATION_SERVICE_URL:`http://127.0.0.1:${upstream.address().port}/api/v1/recommendations`},
  stdio:['ignore','pipe','pipe']});
let stderr='',browser;app.stderr.on('data',chunk=>stderr+=chunk);
try{
  const headers={Authorization:'Basic '+Buffer.from('smartspace:forecast-test').toString('base64')};
  let ready=false;
  for(let i=0;i<50;i++){
    try{if((await fetch(`http://127.0.0.1:${port}/`,{headers})).ok){ready=true;break;}}catch{}
    await new Promise(resolve=>setTimeout(resolve,100));
  }
  assert.ok(ready,stderr);
  browser=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})});
  const context=await browser.newContext({httpCredentials:{username:'smartspace',password:'forecast-test'},viewport:{width:1440,height:1100}});
  const page=await context.newPage();page.setDefaultTimeout(5000);
  const errors=[],posts=[];page.on('pageerror',e=>errors.push(e.message));
  page.on('request',r=>{if(r.method()==='POST')posts.push(new URL(r.url()).pathname);});
  await page.goto(`http://127.0.0.1:${port}/`);
  const submit=async(prompt,fixture)=>{
    result=fixture;status=200;await page.locator('#original-prompt').fill(prompt);
    await page.locator('#route-preview').click();await page.locator('.forecast-model-row').first().waitFor();
    assert.equal(await page.locator('.forecast-model-row').count(),5);
    assert.match(await page.locator('.forecast-status').innerText(),/预测已完成/);
  };
  await submit('写一个300字的白夜行读后感',bookForecast());
  assert.equal(await page.locator('.route-card').count(),0);
  assert.match(await page.locator('.forecast-table').innerText(),/330/);
  await page.locator('.forecast-model-row').first().locator('summary').click();
  assert.match(await page.locator('.forecast-model-row').first().innerText(),/68\.4 \/ 100/);
  assert.equal(await page.locator('.forecast-source').first().getAttribute('href'),'https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct');
  assert.equal(await page.locator('.forecast-source').first().getAttribute('rel'),'noopener noreferrer');
  assert.equal(await page.locator('#route-output').evaluate(el=>el.querySelector('.forecast-results').compareDocumentPosition(el.querySelector('.strict-routes')) & Node.DOCUMENT_POSITION_FOLLOWING),4);
  if(process.env.SCREENSHOT_PATH)await page.locator('.forecast-results').screenshot({path:process.env.SCREENSHOT_PATH});

  await submit('帮我想想怎么完成这件事',reviewForecast());
  assert.match(await page.locator('#route-output').innerText(),/已完成全文直接预测/);
  assert.doesNotMatch(await page.locator('#route-output').innerText(),/尚未进行 DL Token 预测/);
  await page.locator('#route-files').setInputFiles({name:'homework.pdf',mimeType:'application/pdf',buffer:Buffer.from('%PDF-1.4\nFixture text is supplied by the upstream response.')});
  await submit('帮我完成一下这个作业',materialForecast());
  assert.match(await page.locator('.forecast-results').innerText(),/任务与已提取材料文本/);
  assert.match(await page.locator('.forecast-results').innerText(),/仅评估已提取文字/);
  assert.match(await page.locator('#route-output').innerText(),/homework.pdf/);
  assert.equal(requests.at(-1).body.attachments[0].name,'homework.pdf');

  const strict=bookForecast();strict.status='ok';strict.planning_audit.status='ok';
  strict.forecast.domain_status='historical_task_family';strict.forecast.warnings=[];
  strict.forecast.rows[0].calibration={applied:true,reason:'historical_bias_adjustment',interval:{lower:250,upper:420,nominal_coverage:.9}};
  const route={rank:1,label:'节省 Token 推荐',plan_type:'direct',estimated_total_tokens:330,estimated_total_cost_usd:.001,
    overhead_cost_est_usd:0,quality_evidence_status:'configured',steps:[{subtask_id:'DIRECT',model_id:'llama-3.1-8b-instruct',provider:'historical',function:'Solve the equation.',dimensions:['math'],depends_on:[],input_tokens_est:30,output_tokens_est:300,base_task_cost_est_usd:.001,context_cost_est_usd:0,quality_evidence:[]}]};
  strict.routes=[route];strict.recommendations=[{label:'节省 Token 推荐',route}];
  await page.locator('#route-files').setInputFiles([]);
  await submit('Solve 2x + 3 = 7.',strict);
  assert.equal(await page.locator('.route-card').count(),1);
  assert.match(await page.locator('.route-card').innerText(),/完整预计 Token 330/);
  assert.match(await page.locator('#route-output').innerText(),/实际 Token 未知/);
  await page.locator('.forecast-model-row').first().locator('summary').click();
  assert.match(await page.locator('.forecast-model-row').first().innerText(),/不保证本次覆盖率/);

  const unsafe=bookForecast();unsafe.forecast.rows[0].model_id='<img src=x onerror="window.bad=1">';
  unsafe.forecast.rows[0].quality_evidence[0].source_url='javascript:window.bad=1';
  unsafe.forecast.rows[0].quality_evidence[0].setting='<svg onload="window.bad=1">';
  await submit('安全文本展示',unsafe);
  assert.equal(await page.locator('#route-output img,#route-output svg,.forecast-source').count(),0);
  assert.equal(await page.evaluate(()=>window.bad),undefined);

  for(const [code,want] of [['MATERIAL_CORRUPT','文件损坏'],['MATERIAL_EMPTY_TEXT','未提取到可用文字'],
    ['MATERIAL_ENCRYPTED','文件已加密'],['MATERIAL_UNSUPPORTED','不支持'],['MATERIAL_TOO_LARGE','超过处理限制']]){
    result={error:{code,message:'Internal extraction failure'}};status=422;
    await page.locator('#original-prompt').fill(code);await page.locator('#route-preview').click();
    await page.waitForFunction(()=>!document.querySelector('#route-preview').disabled);
    assert.match(await page.locator('#route-output').innerText(),new RegExp(want));
    assert.equal(await page.locator('.forecast-model-row').count(),0);
  }
  await page.setViewportSize({width:390,height:844});
  await submit('移动端预测结果',bookForecast());
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),'The forecast table must scroll inside its container on mobile');
  assert.ok(posts.every(path=>path==='/api/v1/recommendations'),'Forecast page must never execute an LLM task');
  assert.deepEqual(errors,[]);await context.close();
  console.log('Browser general forecasts, review/material warnings, strict math route, safe links, file errors and mobile layout passed.');
}finally{
  if(browser)await browser.close();
  if(app.exitCode===null&&app.signalCode===null){const done=once(app,'exit');app.kill();await done;}
  await new Promise(resolve=>upstream.close(resolve));
}
