import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {randomBytes} from 'node:crypto';
import {createServer, request} from 'node:http';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual} from 'node:util';

const gatewayPath=fileURLToPath(new URL('../../llm/server/index.js',import.meta.url));
const projectRoot=path.resolve(path.dirname(gatewayPath),'../../..');
const checks=[];
const observed=new Map();
const password=randomBytes(24).toString('hex');
const apiKey=randomBytes(24).toString('hex');
const authorization='Basic '+Buffer.from(`smartspace:${password}`).toString('base64');
const fixtures=[
  {id:'success',status:200,body:{schema_version:'1.0',status:'succeeded',final_answer:'合成结果'}},
  {id:'failed-result',status:200,body:{schema_version:'1.0',status:'failed',actual_total_cost_usd:null,
    error:{code:'SYNTHETIC_RUN_FAILURE'}}},
  {id:'conflict',status:409,body:{error:{code:'REQUEST_ID_CONFLICT'}}},
  {id:'running',status:409,body:{error:{code:'REQUEST_RUNNING'}}},
  {id:'invalid',status:422,body:{error:{code:'INVALID_REQUEST',details:[{field:'fixture'}]}}},
  {id:'unavailable',status:503,body:{error:{code:'UPSTREAM_UNAVAILABLE',retryable:false}}},
  {id:'non-json',status:422,raw:'synthetic non-json',expected:502},
  {id:'disconnect',status:503,disconnect:true,expected:502},
  {id:'routes-invalid',status:422,body:{error:{code:'INVALID_REQUEST'}},route:'/api/v1/routes'},
].map(fixture=>({...fixture,payload:{schema_version:'1.0',request_id:'course-'+fixture.id,
  original_prompt:'仅用于 localhost 回归的合成输入',constraints:{budget_usd:0},
  generation:{temperature:0,max_output_tokens:1}}}));
const byId=new Map(fixtures.map(fixture=>[fixture.payload.request_id,fixture]));

function record(name,passed,details={}) {
  checks.push({name,passed,...details});
}
function stats(text) {
  return {bytes:Buffer.byteLength(text),characters:text.length,
    lines:text?text.split('\n').length-(text.endsWith('\n')?1:0):0};
}
async function listen(server,port=0) {
  await new Promise((resolve,reject)=>{
    server.once('error',reject);
    server.listen(port,'127.0.0.1',()=>{server.off('error',reject);resolve();});
  });
  return server.address().port;
}
async function close(server) {
  if(!server.listening)return;
  server.closeAllConnections();
  await new Promise((resolve,reject)=>server.close(error=>error?reject(error):resolve()));
}
async function availablePort() {
  const reservation=createServer();
  const port=await listen(reservation);
  await close(reservation);
  return port;
}
function post(port,route,payload,auth=authorization) {
  return new Promise((resolve,reject)=>{
    const raw=JSON.stringify(payload);
    const req=request({host:'127.0.0.1',port,path:route,method:'POST',agent:false,
      headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(raw),
        ...(auth?{Authorization:auth}:{})}},res=>{
      const chunks=[];
      res.on('data',chunk=>chunks.push(chunk));
      res.on('error',reject);
      res.on('end',()=>{
        const text=Buffer.concat(chunks).toString('utf8');
        let body;
        try {body=JSON.parse(text);} catch {body=null;}
        resolve({status:res.statusCode,body});
      });
    });
    req.setTimeout(10000,()=>req.destroy(new Error('本机测试请求超时')));
    req.on('error',reject);
    req.end(raw);
  });
}

const stub=createServer(async(req,res)=>{
  const chunks=[];
  for await(const chunk of req)chunks.push(chunk);
  let payload;
  try {payload=JSON.parse(Buffer.concat(chunks).toString('utf8'));}
  catch {res.writeHead(400);res.end('{}');return;}
  const fixture=byId.get(payload.request_id);
  if(!fixture){res.writeHead(400);res.end('{}');return;}
  const previous=observed.get(payload.request_id);
  observed.set(payload.request_id,{
    count:(previous?.count||0)+1,
    payload_preserved:isDeepStrictEqual(payload,fixture.payload),
    route_preserved:req.method==='POST'&&req.url===(fixture.route||'/api/v1/run'),
    bearer_preserved:req.headers.authorization===`Bearer ${apiKey}`,
  });
  if(fixture.disconnect){req.socket.destroy();return;}
  res.writeHead(fixture.status,{'Content-Type':'application/json',
    ...([409,503].includes(fixture.status)?{'Retry-After':'0'}:{})});
  res.end(fixture.raw??JSON.stringify(fixture.body));
});
let child;
let childExit;
let gatewayPort;
let stubPort;
let childStdout='';
let childStderr='';
let childResult=null;
let cleanupTimer;
try {
  stubPort=await listen(stub);
  gatewayPort=await availablePort();
  // 只继承启动 Node 必需的环境，不继承任何现有模型地址、密钥或 NODE_OPTIONS。
  const env={};
  for(const name of ['SystemRoot','WINDIR','PATH','Path','PATHEXT','HOME','USERPROFILE','TEMP','TMP','TMPDIR']) {
    if(process.env[name]!==undefined)env[name]=process.env[name];
  }
  Object.assign(env,{HOST:'127.0.0.1',PORT:String(gatewayPort),
    SMARTSPACE_ACCESS_PASSWORD:password,SMARTTOKEN_API_KEY:apiKey,
    SYH_RUN_SERVICE_URL:`http://127.0.0.1:${stubPort}/api/v1/run`,
    SYH_ROUTES_SERVICE_URL:`http://127.0.0.1:${stubPort}/api/v1/routes`,
    PYTHONDONTWRITEBYTECODE:'1'});
  child=spawn(process.execPath,[gatewayPath],{cwd:projectRoot,env,stdio:['ignore','pipe','pipe']});
  childExit=new Promise(resolve=>{
    child.once('exit',(code,signal)=>resolve({exit_code:code,signal}));
    child.once('error',()=>resolve({exit_code:null,signal:null,spawn_error:true}));
  });
  await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(new Error('网关启动超时')),10000);
    const finish=()=>{clearTimeout(timer);resolve();};
    child.stdout.on('data',chunk=>{
      childStdout+=chunk.toString();
      if(childStdout.includes('SmartToken ready:'))finish();
    });
    child.stderr.on('data',chunk=>{childStderr+=chunk.toString();});
    child.once('error',()=>{clearTimeout(timer);reject(new Error('网关启动失败'));});
    child.once('exit',()=>{clearTimeout(timer);reject(new Error('网关提前退出'));});
  });
  const unauthenticated=await post(gatewayPort,'/api/v1/run',fixtures[0].payload,'');
  record('无鉴权请求不转发',unauthenticated.status===401&&observed.size===0,
    {expected_status:401,actual_status:unauthenticated.status});
  for(const fixture of fixtures) {
    const result=await post(gatewayPort,fixture.route||'/api/v1/run',fixture.payload);
    const actual=observed.get(fixture.payload.request_id);
    const expected=fixture.expected??fixture.status;
    const bodyPreserved=fixture.expected!==undefined?
      typeof result.body?.error==='string':isDeepStrictEqual(result.body,fixture.body);
    record(fixture.id,result.status===expected&&bodyPreserved&&actual?.count===1&&
      actual.payload_preserved&&actual.route_preserved&&actual.bearer_preserved,
      {expected_status:expected,actual_status:result.status,body_preserved:bodyPreserved,
        upstream_calls:actual?.count||0,payload_preserved:actual?.payload_preserved||false,
        route_preserved:actual?.route_preserved||false,bearer_preserved:actual?.bearer_preserved||false});
  }
  record('所有已完成请求均仅调用一次上游',observed.size===fixtures.length&&
    [...observed.values()].every(value=>value.count===1),
    {expected_calls:fixtures.length,actual_calls:[...observed.values()].reduce((sum,value)=>sum+value.count,0)});
} catch(error) {
  // 不打印异常消息、请求体或鉴权值，失败只记录错误类型。
  record('测试驱动正常完成',false,{error_type:error.name});
} finally {
  if(child) {
    if(child.exitCode===null&&child.signalCode===null)child.kill();
    childResult=await Promise.race([childExit,new Promise(resolve=>{
      cleanupTimer=setTimeout(()=>{child.kill('SIGKILL');resolve({cleanup_timeout:true});},5000);
    })]);
    clearTimeout(cleanupTimer);
    record('网关子进程已退出',!childResult.cleanup_timeout);
  }
  await close(stub);
  record('本机 stub 已关闭',!stub.listening);
  for(const [name,port] of [['gateway',gatewayPort],['stub',stubPort]]) {
    if(port===undefined)continue;
    const probe=createServer();
    try {
      assert.equal(await listen(probe,port),port);
      record(`${name} 端口已释放`,true);
    } catch {record(`${name} 端口已释放`,false);}
    finally {await close(probe);}
  }
}
console.log(JSON.stringify({suite:'course-gateway',fixture_only:true,loopback_only:true,
  node_version:process.version,checks,
  gateway_child:{argv:[process.execPath,gatewayPath],cwd:projectRoot,pid:child?.pid??null,
    ...childResult,stdout:stats(childStdout),stderr:stats(childStderr)},
  cleanup:{gateway_exited:Boolean(childResult&&!childResult.cleanup_timeout),stub_closed:!stub.listening}},null,2));
process.exitCode=checks.every(check=>check.passed)?0:1;
