/* Thin adapters for the formal four-team integration API. */
import {materialProvenance} from '../core/material-provenance.js';

async function parseError(response,parsed) {
  const data=parsed??await response.json().catch(()=>({}));
  const code=data.error?.code||response.status;
  const message=data.error?.message||data.error||'请求失败';
  return Error(`HTTP ${response.status} · ${code} · ${message}`);
}

export async function requestRoutes(request,{signal,reportContext}={}) {
  const response=await fetch('/api/v1/routes',{
    method:'POST',headers:{'Content-Type':'application/json',...(reportContext?{
      'X-Task-Report-Id':reportContext.id,'X-Task-Session-Id':reportContext.sessionId,
      'X-Task-Created-At':reportContext.createdAt}:{})},
    body:JSON.stringify({...request,...(reportContext?.materials?{_report_materials:materialProvenance(reportContext.materials)}:{})}),signal});
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw await parseError(response,data);
  if(data.routing_view_version!=='1.0'||!Array.isArray(data.routes))
    throw new Error('路线服务返回格式不完整');
  if(data.request_id!==request.request_id)
    throw new Error('路线响应 request_id 与请求不一致');
  return data;
}

export async function runFormal(request,{signal}={}) {
  const response=await fetch('/api/v1/run',{
    method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify(request),signal});
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw await parseError(response,data);
  if(data.request_id!==request.request_id||!['completed','failed'].includes(data.status))
    throw new Error('执行响应身份或结构不匹配；请先用原 request_id 查看记录，不要换 ID 重试');
  return data;
}

export async function fetchRunView(requestId) {
  const response=await fetch('/api/v1/runs/'+encodeURIComponent(requestId)+'/view');
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw await parseError(response);
  return data;
}

export async function integrationStatus() {
  const response=await fetch('/api/integration/status');
  const data=await response.json().catch(()=>({}));
  if(!response.ok) throw await parseError(response);
  return data;
}
