/**
 * DL prediction adapter.
 * Contract source only defines prediction semantics, not an HTTP schema.
 * Our proposed response: {prompt_id, estimates:[{step_id,model_id,
 * predicted_output_tokens,estimated_input_tokens,phase,...}]}.
 */
import {CONFIG} from '../config.js';
import {assertPredictionEnvelope} from '../core/workflow-validation.js';

export async function requestTokenPredictions(planBundle) {
  const plan=planBundle.plans[0];
  if(CONFIG.DEMO_MODE) {
    // We deliberately DO NOT invent numerical token predictions when no DL
    // module is connected. Users may import an explicit labeled sample JSON.
    return {schema_version:'frontend-1.0',prompt_id:plan.prompt_id,
      source:'not_connected',estimates:[],
      notes:'DL 尚未接入。可导入带明确演示标记的预测 JSON，或关闭 DEMO_MODE 调用后端。'};
  }
  const response=await fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}${CONFIG.DL_PREDICTION_PATH}`,{
    method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({task_plans:planBundle})  // avoid losing prompt_template or context_from
  });
  if(!response.ok) {
    const msg=await response.json().catch(()=>({}));
    throw new Error(msg.error||`DL Token 预测接口返回 HTTP ${response.status}`);
  }
  return assertPredictionEnvelope(await response.json(),plan);
}

export async function getModelPool() {
  if(CONFIG.EXECUTION_DEMO_MODE) return {models:[],source:'not_connected'};
  const response=await fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}${CONFIG.MODEL_POOL_PATH}`);
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(data.error||`模型池接口返回 HTTP ${response.status}`);
  if(!Array.isArray(data.models)) throw new Error('模型池需要返回 models 数组');
  return data;
}
