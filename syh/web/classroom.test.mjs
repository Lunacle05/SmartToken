import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
import {resultHtml} from './demo-workbench.js';
const base=new URL('../docs/classroom-2026-11-22/',import.meta.url);
for(const id of ['compound','sales','sorting','breakeven','support']){
  const results=JSON.parse(await readFile(new URL(id+'/results.json',base),'utf8'));
  for(const result of Object.values(results)){
    const html=resultHtml(result);
    assert.match(html,/查看此步骤产物/);
    assert.match(html,/交付结果/);
    assert.doesNotMatch(html,/模拟|Demo|LLM 调用 0/);
    const injected=structuredClone(result);
    injected.trace[0].simulated_output='<script>alert(1)</script>';
    assert.match(resultHtml(injected),/&lt;script&gt;/);
    assert.doesNotMatch(resultHtml(injected),/<script>/);
  }
}
const html=await readFile(new URL('SmartToken-课堂展示.html',base),'utf8');
const scripts=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length,1);
new vm.Script(scripts[0][1]); // Parse exported JavaScript without a browser or network.
assert.match(scripts[0][1],/SHOWCASES/);
assert.match(scripts[0][1],/body.plan_id===EXPORT_PLAN.plan_id/);
assert.match(scripts[0][1],/选择展示任务/);
console.log('Five classroom artifact renderers, escaping and offline export JavaScript syntax passed.');
