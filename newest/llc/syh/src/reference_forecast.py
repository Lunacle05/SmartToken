"""DL reference estimates independent of task-plan/quality approval.

These rows describe a literal Direct text request, not an executable assignment.
They never promote unknown quality or an unreviewed split to a strict route.
"""
from copy import deepcopy
from decimal import Decimal
from syh.src.contracts import require, tokens, DIMENSIONS
from syh.src.optimizer.solver import conservative_feasible


def reference_forecast(request, analysis, material, models, minimum_quality,
                       predict_tokens, public_quality=None):
    audit = analysis['audit']
    proposed = analysis.get('plan') or {}
    proposed_direct = proposed.get('direct_task') or {}
    dimensions = proposed_direct.get('dimensions', [])
    require(isinstance(dimensions,list) and set(dimensions)<=DIMENSIONS,
            'Invalid reference task dimensions','REFERENCE_PREDICTION_INVALID')
    audited = audit.get('status')=='ok' and bool(proposed_direct)
    historical_family = bool(dimensions) and set(dimensions)<= {'coding','math'}
    direct = dict(subtask_id='DIRECT', instruction=request['original_prompt'],
        dimensions=list(dimensions), depends_on=[], input_refs=['original_prompt'], output_type='text')
    plan = dict(schema_version='1.0',request_id=request['request_id'],direct_task=direct,
        subtasks=[],_material_context=material['context_text'])
    if not audited:
        plan['_calibration_disabled_reason']='plan_requires_review'
    elif not historical_family:
        plan['_calibration_disabled_reason']='task_domain_not_calibrated'
    mids=[m['model_id'] for m in models]
    candidates=dict(schema_version='1.0',request_id=request['request_id'],
                    eligible_models={'DIRECT':mids},rejected=[])
    matrix=predict_tokens(plan,candidates,deepcopy(request['generation']))
    require(isinstance(matrix,dict) and matrix.get('request_id')==request['request_id']
            and matrix.get('schema_version')=='1.0' and isinstance(matrix.get('predictor_version'),str)
            and bool(matrix['predictor_version']) and isinstance(matrix.get('predictions'),list),
            'Reference predictor returned an invalid envelope','REFERENCE_PREDICTION_INVALID')
    records=matrix['predictions']
    require(all(isinstance(r,dict) for r in records),'Invalid reference prediction row','REFERENCE_PREDICTION_INVALID')
    keys=[(r.get('subtask_id'),r.get('model_id')) for r in records]
    require(len(keys)==len(set(keys)) and set(keys)=={('DIRECT',mid) for mid in mids},
            'Reference predictor model coverage mismatch','REFERENCE_PREDICTION_INVALID')
    by_model={m['model_id']:m for m in models}
    warnings=['INPUT_TOKENS_APPROXIMATE','REFERENCE_MODELS_NOT_EXECUTABLE']
    if not audited:warnings.append('TASK_PLAN_REQUIRES_REVIEW')
    if material['requires_review']:warnings.append('MATERIAL_REQUIRES_REVIEW')
    if not historical_family:warnings.append('TASK_DOMAIN_NOT_CALIBRATED')
    if 'multimodal' in dimensions:warnings.append('MULTIMODAL_TEXT_ONLY_REFERENCE')
    if 'agents' in dimensions:warnings.append('TOOLS_NOT_EXECUTED')
    rows=[]
    for record in records:
        inp,out=record.get('input_tokens_est'),record.get('output_tokens_est')
        raw=record.get('raw_output_tokens_est',out)
        require(all(tokens(x) for x in (inp,out,raw)),
                'Reference predictor returned invalid token counts','REFERENCE_PREDICTION_INVALID')
        model=by_model[record['model_id']]
        scenario=deepcopy(model);scenario['callable']=True
        if not dimensions:
            eligible,reason=False,'TASK_DIMENSIONS_UNKNOWN'
        else:
            eligible,reason=conservative_feasible(direct,scenario,
                dict(minimum_quality=minimum_quality,allow_unknown_quality=False))
        eligible=eligible and audited and not material['requires_review']
        if not audited:reason='TASK_PLAN_REQUIRES_REVIEW'
        elif material['requires_review']:reason='MATERIAL_REQUIRES_REVIEW'
        evidence=[]
        if public_quality is not None:
            from syh.src.public_quality import evidence_for
            evidence=evidence_for(public_quality,model['model_id'],dimensions)
        total=inp+out
        price=model['pricing']
        cost=(Decimal(inp)*Decimal(str(price['input_usd_per_1m']))
              +Decimal(out)*Decimal(str(price['output_usd_per_1m'])))/Decimal(1_000_000)
        rows.append(dict(model_id=model['model_id'],subtask_id='DIRECT',
            input_tokens_est=inp,output_tokens_est=out,raw_output_tokens_est=raw,
            estimated_total_tokens=total,estimated_cost_usd=float(cost),
            within_budget=cost<=Decimal(str(request['constraints']['budget_usd'])),
            within_context_window=inp+max(out,request['generation']['max_output_tokens'])<=model['context_window_tokens'],
            context_tokens_reserved=inp+max(out,request['generation']['max_output_tokens']),
            output_cap_risk=out>request['generation']['max_output_tokens'],
            calibration=deepcopy(record.get('calibration')),
            strict_quality_eligible=eligible,strict_quality_reason=reason,
            quality_dimensions=list(dimensions),quality_evidence=evidence,
            execution_available=False))
    rows.sort(key=lambda r:(r['estimated_total_tokens'],r['model_id']))
    if any(not row['strict_quality_eligible'] for row in rows):warnings.append('QUALITY_EVIDENCE_INCOMPLETE')
    return dict(status='partial' if material['requires_review'] or not audited else 'ready',
        scope='prompt_and_extracted_materials' if material['sources'] else 'prompt_only',
        plan_basis='audited_direct' if audited else 'direct_reference_pending_review',
        quality_guaranteed=False,domain_status='historical_task_family' if historical_family else 'unvalidated_task_family',
        predictor_version=matrix['predictor_version'],warnings=warnings,rows=rows), matrix
