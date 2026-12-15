/**
 * Execution / refresh adapter. Real token numbers must originate from the
 * executor/provider usage, never from prediction fields or UI estimates.
 */
import {CONFIG} from '../config.js';

export async function beginExecution(planBundle,predictionEnvelope) {
  if(CONFIG.EXECUTION_DEMO_MODE) throw new Error('执行模块当前处于演示模式');
  const response=await fetch(`${CONFIG.API_BASE_URL.replace(/\/$/,'')}${CONFIG.EXECUTION_PATH}`,{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({
      task_plans:planBundle,
      predictions:predictionEnvelope
    })
  });
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(data.error||`执行接口返回 HTTP ${response.status}`);
  if(!data.run_id) throw new Error('执行接口需要返回 run_id');
  return data;
}
export async function getExecution(runId) {
  if(CONFIG.EXECUTION_DEMO_MODE) return null;
  const url=`${CONFIG.API_BASE_URL.replace(/\/$/,'')}${CONFIG.EXECUTION_PATH}/${encodeURIComponent(runId)}`;
  const response=await fetch(url);
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(data.error||`执行状态接口返回 HTTP ${response.status}`);
  return data;
}
