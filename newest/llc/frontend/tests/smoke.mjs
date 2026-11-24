/**
 * Run with `npm test` (Node >=20, zero third-party dependencies).
 * Covers the ML→DL source contract and the proposed front-end response.
 */
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {inspectTaskPlans,assertTaskPlans,assertPredictionEnvelope} from '../js/core/workflow-validation.js';
import {createDemoTaskPlans} from '../js/services/ml-plan-service.js';
import {createSession,appendMessage,getSession,updateWorkflow} from '../js/core/store.js';
import {generateReport} from '../js/services/report-service.js';
import {reportToMarkdown} from '../js/services/markdown-export.js';

// Browser-like localStorage shim for headless Node tests only.
if (!globalThis.localStorage) {
  const memory = new Map();
  globalThis.localStorage = {
    getItem: key => memory.has(key) ? memory.get(key) : null,
    setItem: (key,value) => memory.set(key,String(value)),
    removeItem: key => memory.delete(key)
  };
}

const readJSON=async(name)=>JSON.parse(await readFile(new URL(`../samples/${name}`,import.meta.url),'utf-8'));
const fixture=await readJSON('task_plans.json');
assertTaskPlans(fixture);
assert.equal(fixture.plans[0].subtasks.length,2);
assert.equal(fixture.plans[0].subtasks[1].context_from[0].mode,'full_output');
console.log('✓ Provided task_plans.json v1.0 fixture validates');

const single=createDemoTaskPlans('请简洁地回答我的问题。\n','PX02');
assert.equal(single.plans[0].subtasks.length,1);
assert.equal(single.plans[0].original_prompt,'请简洁地回答我的问题。\n');
assert.equal(single.plans[0].subtasks[0].prompt_template,'请简洁地回答我的问题。\n');
console.log('✓ Demo keeps the complete input and does not invent subtasks');

const bad=structuredClone(fixture);
bad.plans[0].subtasks[0].depends_on=['T2'];
assert.equal(inspectTaskPlans(bad).valid,false);
const bad2=structuredClone(fixture);
bad2.plans[0].subtasks[1].dimensions=['invalid_dimension'];
assert.equal(inspectTaskPlans(bad2).valid,false);
console.log('✓ Cyclic dependency and invalid dimensions are rejected');

const pred=await readJSON('token_predictions.frontend_example.json');
assertPredictionEnvelope(pred,fixture.plans[0]);
assert.equal(pred.estimates.length,2);
const changed=structuredClone(pred);
changed.prompt_id='wrong';
assert.throws(()=>assertPredictionEnvelope(changed,fixture.plans[0]));
console.log('✓ Proposed DL prediction envelope validates and checks prompt_id linkage');

const created=createSession();
appendMessage(created.id,'user','请先计算增长率，然后解释公式');
const session=getSession(created.id);
updateWorkflow(session.id,{
  selectedPromptId:'P001',promptId:'P001',
  planBundle:fixture,predictions:pred,
  execution:null,planSource:'fixture'
});
const originalFetch=globalThis.fetch;
globalThis.fetch=async (url)=>{
  assert.equal(url,'/api/reports/generate');
  return {ok:true,json:async()=>({report:{
    summary:'模型根据会话提出的建议',recommendations:[],
    metrics:{baselineTokens:null,optimizedTokens:null}
  }})};
};
const report=await generateReport(session);
globalThis.fetch=originalFetch;
assert.equal(report.analysis.prompt_id,'P001');
assert.equal(report.metrics.baselineTokens,null);
assert.equal(report.metrics.optimizedTokens,null);
const md=reportToMarkdown(report);
assert.match(md,/ML 任务拆分与 DL Token 预测/);
assert.match(md,/T1/);
assert.match(md,/预测输出 Token/);
console.log('✓ Report includes plan/prediction annex without inventing actual token usage');

console.log('SmartSpace ML/DL integration smoke tests passed.');
