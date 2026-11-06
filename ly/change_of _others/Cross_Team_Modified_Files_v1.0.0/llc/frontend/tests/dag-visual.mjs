import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import path from 'node:path';

const edgePath='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
let chromium;
try {({chromium}=await import('playwright'));}
catch {console.log('Playwright not installed; DAG visual check skipped.');process.exit(0);}

const browser=await chromium.launch({executablePath:edgePath,headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1000}});
const page=await context.newPage();
const outDir=path.resolve('..','..','integration','reports','dag_visual');
await mkdir(outDir,{recursive:true});

await page.goto('http://127.0.0.1:3001/pipeline.html?chat=demo-customer-service');
await page.click('#load-example');
await page.waitForSelector('.dag-node');
assert.equal(await page.locator('.dag-node').count(),2);
assert.equal(await page.locator('.dag-edge').count(),1);
assert.equal(await page.locator('.dag-controls button').count(),3);
await page.click('.dag-zoom-in');
await page.waitForFunction(()=>document.querySelector('.dag-surface').style.transform==='scale(1.1)');
assert.equal(await page.locator('.dag-zoom-reset').innerText(),'110%');
await page.click('.dag-zoom-reset');
await page.waitForFunction(()=>document.querySelector('.dag-surface').style.transform==='scale(1)');
assert.equal(await page.locator('#plan-history option').count(),1);
await page.locator('.dag-node').nth(1).click();
assert.match(await page.locator('#dag-detail').innerText(),/T2/);
assert.match(await page.locator('#dag-detail').innerText(),/T1\.output/);
await page.screenshot({path:path.join(outDir,'desktop-2-step.png'),fullPage:true});

const direct={
  schema_version:'1.0',
  plans:[{
    prompt_id:'DAG-DIRECT',
    original_prompt:'解释数据库索引。',
    planning_method:'rules_ml',
    subtasks:[{
      step_id:'T1',order:1,prompt_template:'解释数据库索引。',
      dimensions:['knowledge'],depends_on:[],context_from:[],
      dimension_confidence:{knowledge:0.82}
    }]
  }]
};
await page.setInputFiles('#import-plan-file',{
  name:'direct.json',mimeType:'application/json',
  buffer:Buffer.from(JSON.stringify(direct))
});
await page.waitForFunction(()=>document.querySelectorAll('.dag-node').length===1);
assert.equal(await page.locator('.dag-edge').count(),0);
assert.match(await page.locator('.dag-node').first().innerText(),/DIRECT · T1/);
assert.match(await page.locator('.dag-node').first().innerText(),/0\.82/);
await page.screenshot({path:path.join(outDir,'desktop-direct.png'),fullPage:true});

const four={
  schema_version:'1.0',
  plans:[{
    prompt_id:'DAG-4STEP',
    original_prompt:'首先读取文件，然后清洗数据，接着生成图表，最后输出分析报告。',
    planning_method:'rules_ml',
    subtasks:[
      {step_id:'T1',order:1,prompt_template:'读取文件',dimensions:['knowledge'],depends_on:[],context_from:[]},
      {step_id:'T2',order:2,prompt_template:'清洗数据',dimensions:['coding'],depends_on:['T1'],context_from:[{step_id:'T1',mode:'full_output'}]},
      {step_id:'T3',order:3,prompt_template:'生成图表',dimensions:['multimodal'],depends_on:['T1'],context_from:[{step_id:'T1',mode:'full_output'}]},
      {step_id:'T4',order:4,prompt_template:'输出分析报告',dimensions:['reasoning'],depends_on:['T2','T3'],context_from:[
        {step_id:'T2',mode:'full_output'},{step_id:'T3',mode:'full_output'}]}
    ]
  }]
};
await page.setInputFiles('#import-plan-file',{
  name:'four-step.json',mimeType:'application/json',
  buffer:Buffer.from(JSON.stringify(four))
});
await page.waitForFunction(()=>document.querySelectorAll('.dag-node').length===4);
assert.equal(await page.locator('.dag-edge').count(),4);
assert.equal(await page.locator('#plan-history option').count(),3);
await page.screenshot({path:path.join(outDir,'desktop-4-step.png'),fullPage:true});

await page.setViewportSize({width:390,height:844});
await page.waitForTimeout(200);
await page.screenshot({path:path.join(outDir,'mobile-4-step.png'),fullPage:true});
const mobileOverflow=await page.locator('.dag-viewport').evaluate(node=>node.scrollWidth>node.clientWidth);
assert.equal(mobileOverflow,true,'DAG viewport should scroll horizontally on mobile instead of overflowing the page');
const before=await page.locator('.dag-viewport').evaluate(node=>({left:node.scrollLeft,top:node.scrollTop}));
await page.locator('.dag-viewport').scrollIntoViewIfNeeded();
await page.evaluate(()=>{window.__gotPointerDown=false;window.__gotPointerMove=false;window.__pointerTarget='';const viewport=document.querySelector('.dag-viewport');viewport.addEventListener('pointerdown',event=>{window.__gotPointerDown=true;window.__pointerTarget=String(event.target.className);});viewport.addEventListener('pointermove',()=>window.__gotPointerMove=true);});
const box=await page.locator('.dag-viewport').boundingBox();
await page.mouse.move(box.x+12,box.y+12);
await page.mouse.down();
await page.mouse.move(box.x-68,box.y-48,{steps:10});
await page.mouse.up();
const after=await page.locator('.dag-viewport').evaluate(node=>({left:node.scrollLeft,top:node.scrollTop}));
assert.notDeepEqual(before,after,'DAG viewport should support pointer dragging');

await browser.close();
console.log('✓ Browser DAG visual checks passed for direct, 2-step, 4-step, history, detail, and mobile');
