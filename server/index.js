/**
 * Local Node.js server:
 * - serves all SmartToken HTML/CSS/JS files
 * - POST /api/chat
 * - POST /api/reports/generate
 *
 * Start from frontend/: npm start  OR  node ../llm/server/index.js
 * Chat, report and execution use the configured local Ollama model.
 * ML planning and DL prediction can stay in browser demo mode independently.
 *
 * IMPORTANT: The shared Basic password protects this demonstration server.
 * Production deployments still need per-user authorization, rate limits,
 * logging policy, dataset storage, and operational monitoring.
 */
import {createServer} from 'node:http';
import {readFile, stat} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {randomUUID,timingSafeEqual} from 'node:crypto';
import {gzipSync} from 'node:zlib';
import {createLocalExecutor} from './local-executor.js';
import {createTaskRecordJournal} from './task-record-journal.js';
import {savePlanningReceipt} from './planning-report-receipt.js';
import {localizeReportLanguage} from './report-language.js';
import {extractMaterials} from './material-bridge.js';
import {CHAT_SYSTEM_PROMPT,REPORT_SYSTEM_PROMPT} from './prompts.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'frontend');
const reportJournal=createTaskRecordJournal(process.env.SMARTSPACE_RECORD_DIR||path.resolve(ROOT,'.smartspace-data')); 
const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || '127.0.0.1';
const API_URL = process.env.LLM_API_URL || '';
const API_KEY = process.env.LLM_API_KEY || '';
const MODEL = process.env.LLM_MODEL || '';
const ACCESS_PASSWORD = process.env.SMARTSPACE_ACCESS_PASSWORD || '';
function numberSetting(name,fallback,{min,max,integer=false}) {
  const raw=process.env[name];
  if(raw===undefined||raw==='')return fallback;
  const value=Number(raw);
  if(!Number.isFinite(value)||value<min||value>max||(integer&&!Number.isInteger(value)))
    throw new Error(`${name} 必须是 ${min} 到 ${max} 之间的${integer?'整数':'数字'}`);
  return value;
}
const TEMPERATURE=numberSetting('LLM_TEMPERATURE',0.25,{min:0,max:2});
const CHAT_MAX_TOKENS=numberSetting('LLM_CHAT_MAX_TOKENS',2048,{min:1,max:8192,integer:true});
const REPORT_MAX_TOKENS=numberSetting('LLM_REPORT_MAX_TOKENS',4096,{min:1,max:8192,integer:true});
const EXECUTION_MAX_TOKENS=numberSetting('LLM_EXECUTION_MAX_TOKENS',2048,{min:1,max:8192,integer:true});
if(MODEL && !ACCESS_PASSWORD && process.env.SMARTSPACE_ALLOW_UNAUTHENTICATED!=='1')
  throw new Error('配置模型时必须设置 SMARTSPACE_ACCESS_PASSWORD；仅本机测试可显式设置 SMARTSPACE_ALLOW_UNAUTHENTICATED=1。');
const EXPECTED_AUTH=ACCESS_PASSWORD
  ?Buffer.from('Basic '+Buffer.from(`smartspace:${ACCESS_PASSWORD}`).toString('base64'))
  :null;
const LOCAL_MODEL_URL = (()=>{
  try {
    const url=new URL(API_URL);
    return url.protocol==='http:' && ['127.0.0.1','localhost','[::1]'].includes(url.hostname);
  } catch { return false; }
})();

const mime = {
  '.html':'text/html; charset=utf-8',
  '.css':'text/css; charset=utf-8',
  '.js':'text/javascript; charset=utf-8',
  '.json':'application/json; charset=utf-8',
  '.png':'image/png',
  '.svg':'image/svg+xml',
  '.md':'text/markdown; charset=utf-8',
};
const sendJSON = (res, status, value) => {
  if(res.destroyed||res.writableEnded)return;
  let body=Buffer.from(JSON.stringify(value));
  const headers={'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','Vary':'Accept-Encoding'};
  if(body.length>16384&&/\bgzip\b/.test(res.req?.headers['accept-encoding']||'')){
    body=gzipSync(body,{level:1});headers['Content-Encoding']='gzip';
  }
  headers['Content-Length']=body.length;
  res.writeHead(status,headers);res.end(body);
};
function requireAccess(req,res) {
  if(!EXPECTED_AUTH)return true;
  const supplied=Buffer.from(req.headers.authorization||'');
  if(supplied.length===EXPECTED_AUTH.length&&timingSafeEqual(supplied,EXPECTED_AUTH))return true;
  res.writeHead(401,{
    'WWW-Authenticate':'Basic realm="SmartToken", charset="UTF-8"',
    'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store'
  });
  res.end('Authentication required');
  return false;
}
function toSafeMessages(input) {
  if (!Array.isArray(input)) throw new Error('messages 必须是数组');
  return input.slice(-30)
    .filter(m=>m && ['system','user','assistant'].includes(m.role) && typeof m.content==='string')
    .map(m=>({role:m.role, content:m.content.slice(0,12000)}));
}
async function readJSON(req,maxBytes=1024*1024) {
  const parts=[]; let length=0;
  for await(const chunk of req) {
    length+=chunk.length;
    if(length>maxBytes)throw Object.assign(new Error('请求体超过允许大小'),{status:413});
    parts.push(chunk);
  }
  try { return JSON.parse(Buffer.concat(parts).toString('utf8')); }
  catch { throw new Error('JSON 请求体无效'); }
}
async function callModelResult(messages,{json=false,maxTokens}={}) {
  if(!API_URL || !MODEL || (!API_KEY && !LOCAL_MODEL_URL)) {
    const error=new Error('未配置 LLM_API_URL / LLM_MODEL；远程模型接口还需要 LLM_API_KEY。');
    error.status=503;
    throw error;
  }
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),120000);
  try {
    const response=await fetch(API_URL,{
      method:'POST',
      headers:{'Content-Type':'application/json',...(API_KEY?{'Authorization':`Bearer ${API_KEY}`}:{})},
      body:JSON.stringify({
        model:MODEL,
        messages,
        temperature:TEMPERATURE,
        ...(maxTokens?{max_tokens:maxTokens}:{}),
        ...(LOCAL_MODEL_URL?{reasoning_effort:'none'}:{}),
        ...(json?{response_format:{type:'json_object'}}:{})
      }),
      signal:controller.signal
    });
    if(!response.ok) {
      const snippet=(await response.text()).slice(0,300);
      const error=new Error(`模型服务返回 ${response.status}：${snippet}`);
      error.status=502;
      throw error;
    }
    const data=await response.json();
    const content=data.choices?.[0]?.message?.content;
    if(typeof content!=='string' || !content.trim()) throw new Error('模型未返回文本');
    return {content,usage:data.usage||null};
  } finally { clearTimeout(timeout); }
}
async function callModel(messages,options) {
  return (await callModelResult(messages,options)).content;
}
const localExecutor=MODEL?createLocalExecutor({
  model:MODEL,invokeModel:messages=>callModelResult(messages,{maxTokens:EXECUTION_MAX_TOKENS})
}):null;
async function chatRoute(req,res) {
  const body=await readJSON(req);
  const messages=toSafeMessages(body.messages);
  const reply=await callModel([
    {role:'system',content:CHAT_SYSTEM_PROMPT},
    ...messages.filter(m=>m.role!=='system')
  ],{maxTokens:CHAT_MAX_TOKENS});
  sendJSON(res,200,{reply});
}
function extractJSON(content) {
  const cleaned=content.trim().replace(/^```(?:json)?\s*/i,'').replace(/\s*```$/,'');
  try { return JSON.parse(cleaned); }
  catch { throw new Error('模型返回了非 JSON 内容，请调整报告提示词或启用 JSON 输出格式。'); }
}
async function reportRoute(req,res) {
  const body=await readJSON(req);
  const messages=toSafeMessages(body.messages).filter(m=>m.role!=='system');
  if(!messages.length) return sendJSON(res,400,{error:'请先提供会话消息'});
  const raw=await callModel([
    {role:'system',content:REPORT_SYSTEM_PROMPT},
    {role:'user',content:'请分析以下会话（JSON 字符串），输出报告：\n'+JSON.stringify(messages).slice(0,32000)}
  ],{json:true,maxTokens:REPORT_MAX_TOKENS});
  const result=extractJSON(raw);
  if(typeof result.summary!=='string'||!Array.isArray(result.recommendations))
    return sendJSON(res,502,{error:'模型报告缺少必需字段'});
  const report={
    id:'rep-'+randomUUID(),
    sessionId:String(body.sessionId||''),
    createdAt:new Date().toISOString(),
    title:String(result.title||'对话 Token 优化报告'),
    scenario:String(result.scenario||'通用对话'),
    source:'backend',
    summary:result.summary,
    findings:Array.isArray(result.findings)?result.findings:[],
    recommendations:result.recommendations,
    roadmap:Array.isArray(result.roadmap)?result.roadmap:[],
    // 将业务采集的真实统计数据接入这里，而不是让生成模型猜测。
    // E.g. from your token-usage ledger + evaluation database.
    metrics:{
      baselineTokens:null, optimizedTokens:null,
      baselineQuality:null, optimizedQuality:null,
      evaluatedSamples:null, qualityUnit:'5 分制'
    },
    methodology:String(result.methodology||'本报告为模型对会话的建议分析，尚未接入 token usage 与质量评估数据。')
  };
  sendJSON(res,200,{report});
}

/*
 * ML/DL collaborators currently exchange a JSON FILE, not an HTTP URL.
 * The routes below are suggested frontend gateways. Configure the actual
 * teammate services using environment variables; otherwise return 501.
 *
 * Never send upstream secrets to the browser. A production deployment needs
 * authz, tenant isolation, rate limiting and auditing around every route.
 */
async function forwardService(req,res,{
  url,apiKey='',method='POST',payload=null,timeoutMs=45000,preserveStatus=false,onResult=null
}) {
  async function finish(status,data){if(onResult)await onResult(data,status);return sendJSON(res,status,data);}
  if(!url) return finish(501,{
    error:'对接服务尚未配置：请在后端配置 ML / DL / Executor 服务地址；也可在前端导入 JSON 文件。'
  });
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),timeoutMs);
  try {
    const response=await fetch(url,{
      method,signal:controller.signal,
      headers:{
        ...(method==='POST'?{'Content-Type':'application/json'}:{}),
        ...(apiKey?{'Authorization':`Bearer ${apiKey}`}:{})
      },
      ...(method==='POST'?{body:JSON.stringify(payload??{})}:{})
    });
    const raw=await response.text();
    if(!response.ok&&!preserveStatus) {
      return await finish(502,{error:`对接服务返回 HTTP ${response.status}`,detail:raw.slice(0,400)});
    }
    let data;
    try {data=JSON.parse(raw);}
    catch {return await finish(502,{error:'对接服务未返回有效 JSON'});}
    return await finish(preserveStatus?response.status:200,data);
  }catch(error) {
    if(onResult)await onResult({error:{message:'分析请求未完成，请返回任务重试。'}},502).catch(()=>{});
    return sendJSON(res,502,{error:'对接服务网络错误或超时',detail:String(error.message||error)});
  }finally {clearTimeout(timer);}
}
async function gatewayML(req,res) {
  const body=await readJSON(req);
  if(typeof body.original_prompt!=='string'||!body.original_prompt.trim()||typeof body.prompt_id!=='string')
    return sendJSON(res,400,{error:'需要 prompt_id 和完整 original_prompt'});
  // Full input_refs content may be included; NEVER send only a filename.
  return forwardService(req,res,{
    url:process.env.ML_PLAN_SERVICE_URL,
    apiKey:process.env.ML_SERVICE_API_KEY,
    payload:body
  });
}
async function gatewayDL(req,res) {
  const body=await readJSON(req);
  const plans=body.task_plans;
  if(plans?.schema_version!=='1.0'||!Array.isArray(plans.plans)||!plans.plans.length)
    return sendJSON(res,400,{error:'需要完整 task_plans JSON：schema_version 1.0 + plans'});
  // Do not discard prompt_template, context_from, input_refs or unknown future fields.
  return forwardService(req,res,{
    url:process.env.DL_TOKEN_SERVICE_URL,
    apiKey:process.env.DL_SERVICE_API_KEY,
    payload:body
  });
}
async function gatewayExecutor(req,res) {
  const body=await readJSON(req);
  if(!body.task_plans?.plans?.length)
    return sendJSON(res,400,{error:'需要 task_plans'});
  if(!process.env.EXECUTION_START_SERVICE_URL) {
    if(!localExecutor)return sendJSON(res,503,{error:'尚未配置本地 Qwen3 模型'});
    try{return sendJSON(res,202,localExecutor.start(body.task_plans));}
    catch(error){return sendJSON(res,400,{error:error.message});}
  }
  return forwardService(req,res,{
    url:process.env.EXECUTION_START_SERVICE_URL,
    apiKey:process.env.EXECUTION_SERVICE_API_KEY,
    payload:body
  });
}
async function gatewayExecutionStatus(req,res,runId) {
  const template=process.env.EXECUTION_STATUS_SERVICE_URL_TEMPLATE||'';
  if(!template) {
    const run=localExecutor?.get(runId);
    return run?sendJSON(res,200,run):sendJSON(res,404,{error:'找不到执行记录'});
  }
  const url=template.replace('{run_id}',encodeURIComponent(runId));
  return forwardService(req,res,{
    url:url===template&&!template.includes('{run_id}')?'':url,
    apiKey:process.env.EXECUTION_SERVICE_API_KEY,
    method:'GET'
  });
}

async function serveStatic(req,res,urlPath,root=ROOT) {
  let pathname;
  try { pathname=decodeURIComponent(urlPath==='/'?'/index.html':urlPath); }
  catch { return sendJSON(res,400,{error:'无效 URL'}); }
  // The landing page must match the gateway's execution policy. Old bookmarks
  // and chat history links enter the same recommendation-only workbench.
  if(process.env.SMARTTOKEN_PLAN_ONLY==='1'&&['/index.html','/pipeline.html'].includes(pathname))
    pathname='/recommendations.html';
  // Preserve the standalone LLC plan-only deployment, but remove its duplicate
  // research pages from the unified SmartToken deployment.
  if(process.env.SMARTTOKEN_PLAN_ONLY!=='1' && root===ROOT &&
     ['/recommendations.html','/pipeline.html','/real.html'].includes(pathname)) {
    res.writeHead(302, {'Location':'/index.html','Cache-Control':'no-store'});
    res.end();
    return;
  }
  const target=path.resolve(root,'.'+pathname);
  if(target!==root && !target.startsWith(root+path.sep))
    return sendJSON(res,403,{error:'Forbidden'});
  try {
    const fstat=await stat(target);
    if(!fstat.isFile()) return sendJSON(res,404,{error:'Not found'});
    const data=await readFile(target);
    const type=mime[path.extname(target).toLowerCase()]||'application/octet-stream';
    res.writeHead(200,{'Content-Type':type,'Cache-Control':'no-cache'});
    res.end(data);
  } catch { sendJSON(res,404,{error:'Not found'}); }
}
createServer(async(req,res)=>{
  if(!requireAccess(req,res))return;
  const pathname=new URL(req.url,'http://localhost').pathname;
  try {
    if(process.env.SMARTTOKEN_PLAN_ONLY==='1'&&req.method==='POST'&&
       ['/api/chat','/api/reports/generate','/api/executions','/api/v1/run'].includes(pathname)){
      return sendJSON(res,405,{error:{code:'EXECUTION_DISABLED',message:'当前部署仅提供方案推荐，不执行模型任务。'}});
    }
    if(req.method==='GET'&&pathname==='/api/task-records') {
      return sendJSON(res,200,{records:await reportJournal.list({summary:new URL(req.url,'http://localhost').searchParams.get('summary')==='1'})});
    }
    if(req.method==='GET'&&pathname.startsWith('/api/task-records/')) {
      const id=pathname.slice('/api/task-records/'.length);
      if(!/^[A-Za-z0-9][\w.-]{0,127}$/.test(id))return sendJSON(res,400,{error:'非法报告编号'});
      const record=await reportJournal.get(id);
      if(!record)return sendJSON(res,404,{error:'未找到这份报告'});
      const etag=JSON.stringify(record.updatedAt);
      if(req.headers['if-none-match']===etag){res.writeHead(304,{'ETag':etag,'Cache-Control':'no-store'});return res.end();}
      res.setHeader('ETag',etag);
      return sendJSON(res,200,{record});
    }
    if(req.method==='PUT'&&pathname==='/api/task-records') {
      const body=await readJSON(req,32*1024*1024);
      const saved=await reportJournal.upsert(body);
      return sendJSON(res,200,{id:saved.id,updatedAt:saved.updatedAt});
    }
    if(req.method==='GET'&&pathname==='/api/integration/status') return sendJSON(res,200,{
      mode:process.env.SMARTTOKEN_PLAN_ONLY==='1'?'reference_forecast':'integrated',
      gateway_build:'unified-v5.5-plan',
      workflow_mode:process.env.SMARTTOKEN_WORKFLOW_MODE==='plan_only'?'plan_only':'execute',
      task_record_journal_api:'v1',
      real_configured:process.env.SMARTTOKEN_PLAN_ONLY!=='1'&&
        Boolean(process.env.SYH_RUN_SERVICE_URL&&process.env.SYH_ROUTES_SERVICE_URL),
      demo_configured:Boolean(process.env.SYH_OFFLINE_SERVICE_BASE_URL),
      usage_policy:'only provider returned Usage is actual'
    });
    if(req.method==='POST'&&pathname==='/api/report-language') {
      try{return sendJSON(res,200,await localizeReportLanguage(await readJSON(req,8*1024*1024)));}
      catch(error){return sendJSON(res,error.statusCode||error.status||503,{error:{code:'REPORT_LANGUAGE_UNAVAILABLE',message:error.message}});}
    }
    if(req.method==='POST'&&pathname==='/api/chat') return await chatRoute(req,res);
    if(req.method==='POST'&&pathname==='/api/v1/materials') {
      const payload=await readJSON(req,12*1024*1024);
      const controller=new AbortController();
      const cancel=()=>{if(!res.writableEnded)controller.abort();};
      res.once('close',cancel);
      try{return sendJSON(res,200,await extractMaterials(payload,{signal:controller.signal}));}
      catch(error){return sendJSON(res,error.status||503,{error:{code:error.code||'MATERIAL_SERVICE_UNAVAILABLE',message:error.message}});}
      finally{res.off('close',cancel);}
    }
    if(req.method==='POST'&&['/api/v1/demo/plan','/api/v1/demo/simulate'].includes(pathname)) return await forwardService(req,res,{
      url:process.env.SYH_OFFLINE_SERVICE_BASE_URL?process.env.SYH_OFFLINE_SERVICE_BASE_URL+pathname:'',
      apiKey:process.env.SMARTTOKEN_API_KEY,payload:await readJSON(req),preserveStatus:true
    });
    if(req.method==='GET'&&pathname.startsWith('/syh-assets/')) {
      const project=path.resolve(ROOT,'..');
      const syhRoot=process.env.SMARTTOKEN_SYH_WEB_ROOT||path.resolve(project,'../syh/web');
      return await serveStatic(req,res,pathname.slice('/syh-assets'.length),syhRoot);
    }
    if(req.method==='POST'&&pathname==='/api/reports/generate') return await reportRoute(req,res);
    if(req.method==='POST'&&pathname==='/api/plans') return await gatewayML(req,res);
    if(req.method==='POST'&&pathname==='/api/token-predictions') return await gatewayDL(req,res);
    if(req.method==='POST'&&pathname==='/api/executions') return await gatewayExecutor(req,res);
    if(req.method==='GET'&&pathname.startsWith('/api/v1/runs/')&&pathname.endsWith('/view')) {
      const match=/^\/api\/v1\/runs\/([A-Za-z0-9][A-Za-z0-9._-]{0,95})\/view$/.exec(pathname);
      if(!match)return sendJSON(res,400,{error:'非法请求 ID'});
      const configured=process.env.SYH_RUN_SERVICE_URL||'';
      const base=configured.endsWith('/api/v1/run')?configured.slice(0,-'/api/v1/run'.length):'';
      return await forwardService(req,res,{
        url:base?base+'/api/v1/runs/'+encodeURIComponent(match[1])+'/view':'',
        apiKey:process.env.SMARTTOKEN_API_KEY,method:'GET',preserveStatus:true
      });
    }
    if(req.method==='POST'&&pathname==='/api/v1/run') return await forwardService(req,res,{
      url:process.env.SYH_RUN_SERVICE_URL,apiKey:process.env.SMARTTOKEN_API_KEY,payload:await readJSON(req),timeoutMs:180000,preserveStatus:true
    });
    if(req.method==='POST'&&pathname==='/api/v1/recommendations') return await forwardService(req,res,{
      url:process.env.SYH_RECOMMENDATION_SERVICE_URL||'',
      apiKey:process.env.SMARTTOKEN_API_KEY,payload:await readJSON(req,12*1024*1024),timeoutMs:120000,preserveStatus:true});
    if(req.method==='POST'&&pathname==='/api/v1/routes') {
      const payload=await readJSON(req,12*1024*1024);
      const context={reportId:req.headers['x-task-report-id'],sessionId:req.headers['x-task-session-id'],createdAt:req.headers['x-task-created-at'],materials:payload._report_materials};
      delete payload._report_materials;
      return await forwardService(req,res,{
        url:process.env.SYH_ROUTES_SERVICE_URL,apiKey:process.env.SMARTTOKEN_API_KEY,payload,preserveStatus:true,timeoutMs:120000,
        onResult:context.reportId?(data)=>savePlanningReceipt(reportJournal,payload,data,context):null
      });
    }
    if(req.method==='GET'&&pathname==='/api/v1/offline/catalog') return await forwardService(req,res,{
      url:process.env.SYH_OFFLINE_SERVICE_BASE_URL?process.env.SYH_OFFLINE_SERVICE_BASE_URL+'/api/v1/offline/catalog':'',
      apiKey:process.env.SMARTTOKEN_API_KEY,method:'GET',preserveStatus:true
    });
    if(req.method==='POST'&&pathname==='/api/v1/offline/routes') return await forwardService(req,res,{
      url:process.env.SYH_OFFLINE_SERVICE_BASE_URL?process.env.SYH_OFFLINE_SERVICE_BASE_URL+'/api/v1/offline/routes':'',
      apiKey:process.env.SMARTTOKEN_API_KEY,payload:await readJSON(req),preserveStatus:true
    });
    if(req.method==='GET'&&pathname==='/api/model-pool') {
      if(!process.env.DL_MODEL_POOL_SERVICE_URL)
        return sendJSON(res,200,{source:'local_ollama',models:MODEL?[{model_id:MODEL}]:[]});
      return await forwardService(req,res,{
        url:process.env.DL_MODEL_POOL_SERVICE_URL,
        apiKey:process.env.DL_SERVICE_API_KEY,
        method:'GET'
      });
    }
    if(req.method==='GET'&&pathname.startsWith('/api/executions/')) {
      const runId=pathname.slice('/api/executions/'.length);
      return await gatewayExecutionStatus(req,res,runId);
    }
    if(req.method==='GET') return await serveStatic(req,res,pathname);
    sendJSON(res,405,{error:'Method not allowed'});
  } catch(error) {
    console.error('[SmartToken API]',error.message);
    sendJSON(res,error.status||500,{error:error.message||'Internal Server Error'});
  }
}).listen(PORT,HOST,()=>{
  console.log(`SmartToken ready: http://${HOST}:${PORT}/`);
  console.log(MODEL?`Chat/report model: ${MODEL}`:'Chat/report model is not configured.');
});
