/* Transport only. Parsing, OCR, source references and review rules stay in Python. */
import {execFile} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const script=fileURLToPath(new URL('../deep_learning/scripts/extract_materials.py',import.meta.url));
let active=0;

export async function extractMaterials(payload,{signal}={}) {
  if(active>=2)throw Object.assign(new Error('文件解析繁忙，请稍后重试。'),{status:429,code:'MATERIAL_BUSY'});
  active++;
  try {
    return await new Promise((resolve,reject)=>{
      const child=execFile(process.env.SMARTTOKEN_PYTHON||'python3',[script],{
        timeout:75000,maxBuffer:16*1024*1024,windowsHide:true,signal
      },(error,stdout)=>{
        let data;
        try{data=JSON.parse(stdout);}catch{
          return reject(Object.assign(new Error('文件解析服务不可用，请检查 Python 运行环境。'),{status:503,code:'MATERIAL_DEPENDENCY_UNAVAILABLE'}));
        }
        if(data.error)return reject(Object.assign(new Error(data.error.message),{status:422,code:data.error.code}));
        if(error)return reject(Object.assign(new Error('文件解析超时或失败。'),{status:503,code:'MATERIAL_SERVICE_UNAVAILABLE'}));
        resolve(data);
      });
      child.stdin.on('error',()=>{});
      child.stdin.end(JSON.stringify(payload));
    });
  }finally{active--;}
}
