import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createLocalExecutor} from '../../llm/server/local-executor.js';

const bundle=JSON.parse(await readFile(new URL('../samples/task_plans.json',import.meta.url),'utf8'));
const prompts=[];
const executor=createLocalExecutor({
  model:'qwen3:8b',
  invokeModel:async messages=>{
    prompts.push(messages.at(-1).content);
    return {
      content:prompts.length===1?'增长率为 20%':'销售额增长了 20%',
      usage:{prompt_tokens:10+prompts.length,completion_tokens:5+prompts.length}
    };
  }
});

const started=executor.start(bundle);
assert.ok(started.run_id);
let result;
for(let i=0;i<30;i++) {
  result=executor.get(started.run_id);
  if(result.status==='completed')break;
  await new Promise(resolve=>setTimeout(resolve,10));
}
assert.equal(result.status,'completed');
assert.equal(result.source,'backend');
assert.equal(result.steps.length,2);
assert.equal(result.steps[0].model_id,'qwen3:8b');
assert.equal(result.steps[0].actual_input_tokens,11);
assert.equal(result.steps[1].actual_output_tokens,7);
assert.match(prompts[1],/增长率为 20%/);
assert.doesNotMatch(prompts[1],/\{\{T1\.output\}\}/);
assert.equal(result.steps[1].output,'销售额增长了 20%');

const invalid=structuredClone(bundle);
invalid.plans[0].subtasks[1].depends_on=['missing'];
assert.throws(()=>executor.start(invalid),/task_plans.json 不符合约定/);
console.log('Local Qwen executor validates plans and records provider usage.');
