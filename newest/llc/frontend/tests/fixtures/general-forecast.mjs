// Controlled UI contract fixtures; these values are not real benchmark results.
const modelIds=['llama-3.1-8b-instruct','qwen3-8b','deepseek-r1-distill-qwen-7b',
  'deephermes-3-llama-3-8b-preview','gemma-2-9b-it'];
export function bookForecast(){
  return {routing_view_version:'1.0',data_mode:'recommendation_forecast',objective:'total_tokens',
    status:'infeasible',reference_model_count:5,execution_supported:false,actual_total_tokens:null,
    missing_routes:3,routes:[],recommendations:[
      {preference:'cost_first',label:'节省 Token 推荐',route:null},
      {preference:'balanced',label:'均衡推荐',route:null},
      {preference:'quality_first',label:'质量推荐',route:null}],
    planning_audit:{status:'ok',reasons:[]},
    task_plan:{direct_task:{subtask_id:'DIRECT',dimensions:['knowledge','instruction_following'],dimension_confidence:{knowledge:.91,instruction_following:.89}},subtasks:[]},
    candidate_rejections:[{reason_code:'QUALITY_UNKNOWN'}],notes:[],rejections:[],
    forecast:{status:'ready',scope:'prompt_only',plan_basis:'audited_direct',quality_guaranteed:false,
      domain_status:'unvalidated_task_family',warnings:['QUALITY_EVIDENCE_INCOMPLETE','TASK_DOMAIN_NOT_CALIBRATED','INPUT_TOKENS_APPROXIMATE'],
      rows:modelIds.map((model_id,i)=>({model_id,input_tokens_est:30,output_tokens_est:300+i*10,
        raw_output_tokens_est:300+i*10,estimated_total_tokens:330+i*10,estimated_cost_usd:0.001+i*.0001,
        within_budget:i!==4,within_context_window:i!==3,output_cap_risk:i===2,
        calibration:{applied:false,reason:'task_domain_not_calibrated',interval:null},
        strict_quality_eligible:false,strict_quality_reason:'QUALITY_UNKNOWN',quality_dimensions:['knowledge','instruction_following'],
        quality_evidence:i===0?[{model_id,dimension:'knowledge',benchmark:'Fixture benchmark',score:68.4,scale_max:100,
          source_url:'https://huggingface.co/meta-llama/Llama-3.1-8B-Instruct',source_revision:'fixture-revision',retrieved_on:'2026-11-21',
          setting:'5-shot; original publisher setting',evidence_status:'reference_only',comparability_group:'fixture-cohort',metric:'accuracy'}]:[]}))}};
}
export function reviewForecast(){
  const view=bookForecast();view.status='needs_review';
  view.planning_audit={status:'needs_review',reasons:['uncertain_labels']};
  view.forecast.status='partial';view.forecast.plan_basis='direct_reference_pending_review';
  view.forecast.warnings.push('TASK_PLAN_REQUIRES_REVIEW');
  view.forecast.rows.forEach(row=>row.calibration.reason='plan_requires_review');
  return view;
}
export function materialForecast(){
  const view=reviewForecast();view.forecast.scope='prompt_and_extracted_materials';
  view.forecast.warnings.push('MATERIAL_REQUIRES_REVIEW','MULTIMODAL_TEXT_ONLY_REFERENCE');
  view.materials={requires_review:true,extracted_text_chars:80,context_chars:180,
    warnings:['PDF_NON_TEXT_CONTENT_UNVERIFIED'],sources:[{name:'homework.pdf',sha256:'a'.repeat(64),
      extraction_method:'pdf_text',extracted_text_chars:80,references:[{ref:'page:1'}]}]};
  view.forecast.rows.forEach(row=>row.calibration.reason='materials_present');
  return view;
}
