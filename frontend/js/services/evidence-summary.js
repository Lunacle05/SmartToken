import {topThreeCandidateRows} from './candidate-evidence-view.js';
/** Research ledger excerpts for plan-only customer reports. Not routing scores. */
/** Return ONLY current route task TOP-3. Never leak all seven into reports. */
export function selectedCandidateEvidence(report) {
  const snapshot=report?.selection?.planned_route;
  if(!snapshot)return [];
  const preference=report?.selection?.preference||'balanced';
  const shortlist=report?.optimization?.candidate_top3_by_preference?.[preference];
  const taskRows=(shortlist&&shortlist.plan_type===snapshot.plan_type)
    ?shortlist.candidates_by_task
    :report?.optimization?.candidate_model_evidence_by_plan_type?.[snapshot.plan_type];
  if(!taskRows||typeof taskRows!=='object')return [];
  const chosenByTask=new Map((snapshot.steps||[]).map(s=>[s.subtask_id,s.model_id]));
  const tasks=new Set((snapshot.steps||[]).map(s=>s.subtask_id));
  return [...tasks].flatMap(subtaskId=>{
    const rows=taskRows[subtaskId];
    const selectedModelId=chosenByTask.get(subtaskId);
    if(!Array.isArray(rows))return [];
    // Import is module level, pure and side-effect free.
    return topThreeCandidateRows(rows,{selectedModelId,preference})
      .map(row=>({subtaskId,...row}));
  });
}


export function officialBenchmarkFacts(row) {
  const official=Object.entries(row?.official_raw_evidence_by_dimension||{}).flatMap(([dimension,info])=>{
    const metrics=Array.isArray(info?.benchmarks)?info.benchmarks:[];
    if(!metrics.length)return [{dimension,status:info?.status||'not_available',
      metric:null,url:info?.claim_source_url||null}];
    return metrics.map(metric=>({dimension,status:'published_raw_benchmark',
      metric:`${metric.benchmark}: ${metric.value}${metric.unit==='percent'?'%':` ${metric.unit}`}`,
      url:metric.source_url||null}));
  });
  const epoch=Object.entries(row?.epoch_source_native_evidence_by_dimension||{}).flatMap(([dimension,metrics])=>
    Array.isArray(metrics)?metrics.map(metric=>({dimension,status:'external_native_benchmark',
      metric:`Epoch AI ${metric.benchmark}: ${metric.value}${metric.unit==='percent'?'%':` ${metric.unit}`}`,
      url:metric.source_url||null})):[]);
  return [...official,...epoch];
}

export function evidenceSummaryText(row,limit=2) {
  const facts=officialBenchmarkFacts(row);
  if(!facts.length)return '未找到对应任务维度的官网证据';
  return facts.slice(0,limit).map(f=>
    f.metric?`${f.dimension} ${f.metric}`:`${f.dimension} ${f.status}`).join('; ')
      +(facts.length>limit?`；另 ${facts.length-limit} 项见完整报告或官网数据台账`:'');
}
