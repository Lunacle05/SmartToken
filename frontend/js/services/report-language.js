/** Localize an export copy; persisted report/evidence remain in their original form. */
import {CONFIG} from '../config.js';
import {translateText} from '../core/i18n.js';

const projectionCache=new Map();
const transports=new WeakMap();
let transportSequence=0;

const DISPLAY_FIELDS=new Set(['task_prompt','scenario','title','summary','content','text','message','function','instruction',
  'answer','final_answer','final_answer_real','course_mock_answer',
  'task_summary','label','note','detail','description','reason','validation','methodology','prompt_template',
  'plan_shape','dag_text','candidate_note','ranking_basis','prediction_vs_measured','preview_recompute_note',
  'selection_explanation','official_raw_benchmark_policy','callable_model','error',
  'findings','limitations','completed','differences','missing_inputs','recommendations','steps','warnings']);
const PRIVATE_BRANCHES=new Set(['request','original_prompt','raw_request','raw_response','metadata','materials','sources',
  'source_materials','attachments','metrics','planner_usage','usage','planning_scores','planning_score_methods','independent_benchmark_scores']);
const CJK=/\p{Script=Han}/u;
const TECHNICAL_WORDS=/\b(?:AI|API|LLM|ML|DL|GPT|GPU|CPU|DAG|OCR|SDK|HTTP|HTTPS|URI|URL|ID|JSON|CSV|PDF|HTML|SQL|RMB|USD|ROI|Token|Tokens|Tokenizer|Direct|Split|Optimization|Provider|Actual|SmartToken|Ollama|LiveBench|Top|Python|Java|JavaScript|TypeScript|React|Vue|Flask|Django|FastAPI|Node|Docker|Linux|Windows|Git|Excel|PowerPoint|Word|null|true|false)\b/gi;

export const reportLanguageError=(language)=>language==='en'
  ?'The report could not be fully translated. Check the local Ollama service and try exporting again.'
  :'报告未能完整翻译，请检查本地 Ollama 服务后重新导出。';

/** Only explicitly named presentation fields can be sent to a translator. */
export function reportDisplayEntries(report) {
  const entries=[];
  function walk(value,path=[],field='',depth=0) {
    if(depth>70)throw new Error('Report nesting exceeds the localization limit');
    if(typeof value==='string') {
      if(DISPLAY_FIELDS.has(field)&&value.trim())entries.push({path,text:value});
      return;
    }
    if(Array.isArray(value)) {value.forEach((item,index)=>walk(item,[...path,index],field,depth+1));return;}
    if(!value||typeof value!=='object')return;
    for(const [key,item] of Object.entries(value)) {
      if(PRIVATE_BRANCHES.has(key)||/metadata$/i.test(key)||['__proto__','constructor','prototype'].includes(key))continue;
      if(key==='planning_diagnostics') {
        if(item?.missing_inputs)walk(item.missing_inputs,[...path,key,'missing_inputs'],'missing_inputs',depth+1);
        continue;
      }
      walk(item,[...path,key],key,depth+1);
    }
  }
  walk(report);
  return entries;
}

function protectedLiterals(text) {
  // Paths, filenames, quoted code, model versions, task IDs, and snake_case keys.
  return text.match(/https?:\/\/[^\s<>，。；）)]+|`[^`\n]+`|(?:[A-Za-z]:\\|\/)[A-Za-z0-9_./\\:-]+|[\p{L}\p{N}_-]+\.(?:csv|xlsx?|json|pdf|docx?|pptx?|txt|md|py|js|ts|css|sql|sh|ya?ml|html|png|jpg|svg|zip)\b|\b[A-Za-z][A-Za-z0-9_.-]*:[A-Za-z0-9_.-]+\b|\b(?:gpt|chatgpt|qwen|deepseek|claude|gemini|gemma|llama|mistral|mixtral|phi|command|jamba|nova|sonar|ernie|glm|grok|doubao|kimi|hunyuan|internlm|baichuan)[A-Za-z0-9_]*[-/.][A-Za-z0-9_.:/-]+\b|\b[A-Z][a-z]+(?:[A-Z][A-Za-z]*)+\b|\b[A-Za-z][A-Za-z0-9_.-]*\d[A-Za-z0-9_.-]*\b|\b[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+\b/gu)||[];
}
function proseOnly(text) {
  let prose=text;
  for(const literal of protectedLiterals(text))prose=prose.split(literal).join(' ');
  return prose.replace(/\bModel Evaluation\b/g,' ').replace(TECHNICAL_WORDS,' ');
}
export function needsReportTranslation(text,language) {
  const prose=proseOnly(text);
  return language==='en'?CJK.test(prose):/[A-Za-z]{3,}/.test(prose);
}

export function validReportTranslation(source,translated,language) {
  if(typeof translated!=='string'||!translated.trim())return false;
  const numerals=text=>(text.match(/[+-]?\d+(?:[.,]\d+)*/g)||[]).sort();
  if(JSON.stringify(numerals(source))!==JSON.stringify(numerals(translated)))return false;
  for(const literal of protectedLiterals(source)) {
    if(source.split(literal).length!==translated.split(literal).length)return false;
  }
  const prose=proseOnly(translated);
  if(language==='en')return !CJK.test(prose)&&(/[A-Za-z]/.test(prose)||!CJK.test(proseOnly(source)));
  return !needsReportTranslation(source,'zh')||(CJK.test(prose)&&!needsReportTranslation(translated,'zh'));
}

function assignPath(target,path,value) {
  let cursor=target;
  for(let i=0;i<path.length-1;i++) {
    const key=path[i];
    cursor[key]??=typeof path[i+1]==='number'?[]:{};
    cursor=cursor[key];
  }
  cursor[path.at(-1)]=value;
}
function pathValue(target,path) {return path.reduce((value,key)=>value?.[key],target);}

export async function prepareReportLanguage(report,language,{fetchImpl=globalThis.fetch}={}) {
  if(!['en','zh'].includes(language)||!report||typeof report!=='object'||Array.isArray(report))
    throw new Error(reportLanguageError(language));
  const copy=JSON.parse(JSON.stringify(report));
  const entries=reportDisplayEntries(copy).filter(({path,text})=>{
    if(!needsReportTranslation(text,language))return false;
    const authored=translateText(text,language);
    if(authored!==text&&validReportTranslation(text,authored,language)) {
      assignPath(copy,path,authored);return false;
    }
    return true;
  });
  if(!entries.length)return copy;
  const projection={};
  for(const {path,text} of entries)assignPath(projection,path,text);
  try {
    const url=CONFIG.API_BASE_URL.replace(/\/$/,'')+'/api/report-language';
    if(!transports.has(fetchImpl))transports.set(fetchImpl,++transportSequence);
    const body=JSON.stringify({report:projection,language});
    const key=JSON.stringify([url,transports.get(fetchImpl),body]);
    let pending=projectionCache.get(key);
    if(!pending) {
      pending=Promise.resolve().then(async()=>{
        const response=await fetchImpl(url,{method:'POST',credentials:'same-origin',
          headers:{'Content-Type':'application/json'},body,signal:AbortSignal.timeout(95000)});
        if(!response.ok)throw new Error(reportLanguageError(language));
        const result=await response.json();
        if(result.language!==language||!result.report)throw new Error(reportLanguageError(language));
        const translatedProjection={};
        for(const {path,text} of entries) {
          const translated=pathValue(result.report,path);
          if(!validReportTranslation(text,translated,language))throw new Error(reportLanguageError(language));
          assignPath(translatedProjection,path,translated);
        }
        return translatedProjection;
      });
      projectionCache.set(key,pending);
      while(projectionCache.size>16)projectionCache.delete(projectionCache.keys().next().value);
      pending.catch(()=>{if(projectionCache.get(key)===pending)projectionCache.delete(key);});
    }
    const translatedProjection=await pending;
    for(const {path,text} of entries) {
      const translated=pathValue(translatedProjection,path);
      if(!validReportTranslation(text,translated,language))throw new Error(reportLanguageError(language));
      assignPath(copy,path,translated);
    }
    return copy;
  }catch {
    throw new Error(reportLanguageError(language));
  }
}
