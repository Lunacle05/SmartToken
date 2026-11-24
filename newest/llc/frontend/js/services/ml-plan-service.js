/**
 * ML planning adapter.
 *
 * Actual required artifact: UTF-8 task_plans.json v1.0.
 * Suggested browser API: POST /api/plans.
 *
 * No extra LLM is called in demo mode. Simple prompts produce exactly one
 * executable subtask. A two-step fixture matches the uploaded specification.
 */
import {CONFIG} from '../config.js';
import {assertTaskPlans} from '../core/workflow-validation.js';

export function createDemoTaskPlans(originalPrompt, promptId, material='') {
  const original=String(originalPrompt||'');
  if(!original) throw new Error('请先输入完整原始 Prompt');
  const supplement=String(material||'').trim();
  // Only this known example uses a two-step split; generic user prompts stay
  // as a single executable instruction instead of inventing new objectives.
  const isExample=/2024年销售额100/.test(original)&&/2025年120/.test(original)&&/增长率/.test(original);
  const plan={
    prompt_id:promptId,
    original_prompt:original,
    planning_method:'rules_ml',
    subtasks:isExample?[
      {
        step_id:'T1',order:1,
        prompt_template:'根据2024年销售额100、2025年销售额120，计算增长率。给出公式和数值结果。',
        dimensions:['math','reasoning'],depends_on:[],context_from:[]
      },
      {
        step_id:'T2',order:2,
        prompt_template:'根据计算结果 {{T1.output}}，用中文简要解释销售额变化，并引用计算结果。',
        dimensions:['reasoning','multilingual','instruction_following'],
        depends_on:['T1'],context_from:[{step_id:'T1',mode:'full_output'}]
      }
    ]:[{
      step_id:'T1',order:1,
      prompt_template:original+(supplement?`\n\n附带资料（原文）：\n${supplement}`:''),
      dimensions:['instruction_following'],depends_on:[],context_from:[]
    }]
  };
  if(supplement) plan.input_refs=[{ref_id:'user-inline-material',content:supplement,source:'frontend_text'}];
  const bundle={schema_version:'1.0',plans:[plan]};
  return assertTaskPlans(bundle);
}

export async function requestTaskPlans({promptId,originalPrompt,material='',constraints=null,generation=null}) {
  if(!String(originalPrompt||'').trim()) throw new Error('不能提交空的 Prompt');
  if(CONFIG.DEMO_MODE) return createDemoTaskPlans(originalPrompt,promptId,material);
  const body={
    prompt_id:promptId,
    original_prompt:originalPrompt,
    ...(constraints?{constraints}:{}),
    ...(generation?{generation}:{}),
    ...(material?.trim()?{input_refs:[{ref_id:'user-inline-material',content:material,source:'frontend_text'}]}:{})
  };
  const response=await fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}${CONFIG.ML_PLAN_PATH}`,{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
  });
  if(!response.ok) {
    const msg=await response.json().catch(()=>({}));
    throw new Error(msg.error||`ML 规划接口返回 HTTP ${response.status}`);
  }
  const data=await response.json();
  return assertTaskPlans(data);
}
