import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {buildDagModel} from '../js/components/dag-view.js';
import {assertTaskPlans} from '../js/core/workflow-validation.js';

const fixture=JSON.parse(await readFile(new URL('../samples/task_plans.json',import.meta.url),'utf-8'));
assertTaskPlans(fixture);
const plan=fixture.plans[0];

const direct=buildDagModel({
  prompt_id:'direct',original_prompt:'direct',planning_method:'rules_ml',
  subtasks:[{step_id:'T1',order:1,prompt_template:'answer',dimensions:['knowledge'],
    depends_on:[],context_from:[],dimension_confidence:{knowledge:0.8}}]
});
assert.equal(direct.valid,true);
assert.equal(direct.direct,true);
assert.equal(direct.nodes.length,1);
assert.equal(direct.edges.length,0);
assert.equal(direct.nodes[0].confidence,0.8);
assert.deepEqual(direct.nodes[0].inputRefs,['original_prompt']);

const two=buildDagModel(plan);
assert.equal(two.valid,true);
assert.equal(two.nodes.length,2);
assert.equal(two.edges.length,1);
assert.equal(two.edges[0].from,'T1');
assert.equal(two.edges[0].to,'T2');
assert.deepEqual(two.nodes[1].inputRefs,['original_prompt','T1.output']);

const three=buildDagModel({
  prompt_id:'three',original_prompt:'three',planning_method:'rules_ml',
  subtasks:[
    {step_id:'T1',order:1,prompt_template:'one',dimensions:['reasoning'],depends_on:[],context_from:[]},
    {step_id:'T2',order:2,prompt_template:'two',dimensions:['math'],depends_on:['T1'],context_from:[{step_id:'T1',mode:'full_output'}]},
    {step_id:'T3',order:3,prompt_template:'three',dimensions:['knowledge'],depends_on:['T2'],context_from:[{step_id:'T2',mode:'full_output'}]}
  ]
});
assert.equal(three.nodes.length,3);
assert.equal(three.edges.length,2);
assert.deepEqual(three.edges.map(edge=>edge.label),['T1 → T2','T2 → T3']);

const four=buildDagModel({
  prompt_id:'four',original_prompt:'four',planning_method:'rules_ml',
  subtasks:[
    {step_id:'T1',order:1,prompt_template:'one',dimensions:['reasoning'],depends_on:[],context_from:[]},
    {step_id:'T2',order:2,prompt_template:'two',dimensions:['math'],depends_on:['T1'],context_from:[{step_id:'T1',mode:'full_output'}]},
    {step_id:'T3',order:3,prompt_template:'three',dimensions:['knowledge'],depends_on:['T1'],context_from:[{step_id:'T1',mode:'full_output'}]},
    {step_id:'T4',order:4,prompt_template:'four',dimensions:['coding'],depends_on:['T2','T3'],context_from:[
      {step_id:'T2',mode:'full_output'},{step_id:'T3',mode:'full_output'}]}
  ]
});
assert.equal(four.nodes.length,4);
assert.equal(four.edges.length,4);

const failed=buildDagModel(plan,{status:'failed',steps:[{step_id:'T2',status:'failed'}]});
assert.equal(failed.nodes.find(node=>node.id==='T2').status,'failed');

assert.throws(()=>buildDagModel({
  prompt_id:'cycle',original_prompt:'cycle',planning_method:'rules_ml',
  subtasks:[
    {step_id:'T1',order:1,prompt_template:'one',dimensions:['reasoning'],depends_on:['T2'],context_from:[]},
    {step_id:'T2',order:2,prompt_template:'two',dimensions:['math'],depends_on:['T1'],context_from:[]}
  ]
}),/Cyclic dependency/);

console.log('✓ DAG model covers direct, 2-step, 3-step, 4-step, status, refs, and cycle rejection');
