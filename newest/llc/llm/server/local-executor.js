import {randomUUID} from 'node:crypto';
import {assertTaskPlans} from '../../frontend/js/core/workflow-validation.js';
import {EXECUTION_SYSTEM_PROMPT} from './prompts.js';

const actualCount=value=>Number.isInteger(value)&&value>=0?value:null;

function renderPrompt(step,outputs) {
  let prompt=step.prompt_template.replace(/\{\{([A-Za-z0-9_-]+)\.output\}\}/g,(_,id)=>{
    if(!outputs.has(id))throw new Error(`缺少上游步骤 ${id} 的输出`);
    return outputs.get(id);
  });
  for(const context of step.context_from) {
    if(step.prompt_template.includes(`{{${context.step_id}.output}}`))continue;
    if(!outputs.has(context.step_id))throw new Error(`缺少上游步骤 ${context.step_id} 的输出`);
    prompt+=`\n\n上游步骤 ${context.step_id} 的完整输出：\n${outputs.get(context.step_id)}`;
  }
  if(prompt.length>40000)throw new Error('子任务输入超过 40000 字符，请缩短资料或拆分计划');
  return prompt;
}

export function createLocalExecutor({model,invokeModel}) {
  if(!model||typeof invokeModel!=='function')throw new Error('需要本地模型和调用函数');
  const runs=new Map();

  async function execute(run,plan) {
    const outputs=new Map();
    run.status='running';
    for(const step of plan.subtasks) {
      const record=run.steps.find(item=>item.step_id===step.step_id);
      record.status='running';
      try {
        const prompt=renderPrompt(step,outputs);
        const result=await invokeModel([
          {role:'system',content:EXECUTION_SYSTEM_PROMPT},
          {role:'user',content:prompt}
        ]);
        if(typeof result?.content!=='string'||!result.content.trim())
          throw new Error('模型未返回子任务文本');
        record.output=result.content;
        record.actual_input_tokens=actualCount(result.usage?.prompt_tokens);
        record.actual_output_tokens=actualCount(result.usage?.completion_tokens);
        record.status='completed';
        outputs.set(step.step_id,result.content);
      } catch(error) {
        record.status='failed';
        record.error=String(error.message||error).slice(0,300);
        run.status='failed';
        run.finished_at=new Date().toISOString();
        return;
      }
    }
    run.status='completed';
    run.finished_at=new Date().toISOString();
  }

  return {
    start(bundle) {
      assertTaskPlans(bundle);
      if(bundle.plans.length!==1)throw new Error('每次只能执行一个已选中的计划');
      const plan=bundle.plans[0];
      if(plan.subtasks.length>30)throw new Error('单次执行最多 30 个子任务');
      const run={
        run_id:'run-'+randomUUID(),prompt_id:plan.prompt_id,source:'backend',
        status:'queued',started_at:new Date().toISOString(),finished_at:null,
        planning_usage:null,
        steps:plan.subtasks.map(step=>({
          step_id:step.step_id,model_id:model,status:'pending',
          actual_input_tokens:null,actual_output_tokens:null,output:null
        }))
      };
      if(runs.size>=100)runs.delete(runs.keys().next().value);
      runs.set(run.run_id,run);
      queueMicrotask(()=>{void execute(run,plan);});
      return structuredClone(run);
    },
    get(runId) {
      const run=runs.get(runId);
      return run?structuredClone(run):null;
    }
  };
}
