import assert from 'node:assert/strict';
import {requestAssistantReply} from '../js/services/chat-service.js';
import {requestTaskPlans} from '../js/services/ml-plan-service.js';

const calls=[];
const storage=new Map();
globalThis.localStorage={
  getItem:key=>storage.get(key)??null,
  setItem:(key,value)=>storage.set(key,String(value)),
  removeItem:key=>storage.delete(key)
};
globalThis.fetch=async (url,options)=>{
  calls.push({url,options});
  return {ok:true,json:async()=>{
    if(url==='/api/chat')return {reply:'来自本地 Qwen3 的回复'};
    if(url==='/api/plans')return {
      schema_version:'1.0',
      plans:[{
        prompt_id:'P1',
        original_prompt:'请用一句话回答',
        planning_method:'rules_ml',
        subtasks:[{
          step_id:'T1',order:1,prompt_template:'请用一句话回答',
          dimensions:['instruction_following'],depends_on:[],context_from:[]
        }]
      }]
    };
    if(url==='/api/executions')return {run_id:'run-local',status:'queued'};
    if(url==='/api/executions/run-local')return {run_id:'run-local',status:'completed',source:'backend'};
    return {report:{summary:'本地 Qwen3 生成的报告',recommendations:[],metrics:{baselineTokens:null}}};
  }};
};

const session={id:'qwen-test',messages:[{role:'user',content:'请用一句话回答'}]};
const reply=await requestAssistantReply(session);
assert.equal(reply,'来自本地 Qwen3 的回复');
assert.equal(calls[0].url,'/api/chat');
assert.equal(JSON.parse(calls[0].options.body).messages[0].content,'请用一句话回答');

const plan=await requestTaskPlans({promptId:'P1',originalPrompt:'请用一句话回答'});
assert.equal(plan.plans[0].prompt_id,'P1');
assert.equal(calls[1].url,'/api/plans','ML 规划应请求已配置的后端接口');

const {generateReport}=await import('../js/services/report-service.js');
const report=await generateReport(session);
assert.equal(report.summary,'本地 Qwen3 生成的报告');
assert.equal(calls[2].url,'/api/reports/generate');
assert.equal(report.metrics.baselineTokens,null);

const {beginExecution,getExecution}=await import('../js/services/execution-service.js');
const started=await beginExecution(plan,null);
assert.equal(started.run_id,'run-local');
assert.equal((await getExecution(started.run_id)).status,'completed');
assert.equal(calls[3].url,'/api/executions');
assert.equal(JSON.parse(calls[3].options.body).task_plans.plans[0].prompt_id,'P1');

console.log('Local Qwen chat/report/execution and independent ML demo mode passed.');
