"""Pure recommendation service: deliberately has no execution adapter or runner."""
from copy import deepcopy
from syh.src.contracts import require, validate_request, validate_models
from syh.src.optimizer.costs import CostPolicy, validate_policy
from syh.src.optimizer.solver import conservative_feasible
from syh.src.optimizer.routes import rank_routes


class RecommendationService:
    def __init__(self, *, analyze, predict_tokens, models, minimum_quality,
                 quality_source, evidence, objective='total_tokens', public_quality=None):
        validate_models(models)
        require(1 <= len(models) <= 8, 'Recommendation search supports at most 8 reviewed reference models')
        self.analyze = analyze
        self.predict_tokens = predict_tokens
        self.models = deepcopy(models)
        # Catalog availability is public truth; allocation is a private scenario.
        for model in self.models:
            model['callable'] = False
        self.policy = CostPolicy(objective=objective, input_includes_context=False,
            quality_mode='bottleneck_0_1',quality_source=quality_source,
            minimum_quality=deepcopy(minimum_quality))
        validate_policy(self.policy, self.models)
        self.evidence = deepcopy(evidence)
        self.public_quality = deepcopy(public_quality)

    def _base(self, request):
        return dict(routing_view_version='1.0', recommendation_version='1.0',
            request_id=request['request_id'], data_mode='recommendation_forecast',
            objective=self.policy.objective, execution_supported=False, execution_performed=False,
            inference_api_calls=0, callable_model_count=0, reference_model_count=len(self.models),
            actual_total_tokens=None, actual_cost_usd=None, observed_quality=None,
            realized_saving_rate=None, usage_status='not_observed',
            uncertainty=dict(calibration_status='not_calibrated_for_this_request',
                             prediction_interval=None, confidence_level=None),
            evidence=deepcopy(self.evidence))

    def recommend(self, request):
        validate_request(request)
        require(not any(request.get(k) for k in ('material','input_refs')),
                'Supply actual file bytes in attachments; external material references are not read',
                'MATERIAL_NOT_SUPPORTED')
        from syh.src.materials import extract_materials
        material = extract_materials(request.get('attachments', []))
        # Only the frozen user instruction contract reaches the task planner.
        # Source documents can contain commands; these remain source data.
        request = {k: deepcopy(request[k]) for k in (
            'schema_version', 'request_id', 'original_prompt', 'constraints', 'generation')}
        analysis = self.analyze(deepcopy(request))
        require(isinstance(analysis,dict) and isinstance(analysis.get('audit'),dict),
                'Expected audited local task analysis')
        audit = analysis['audit']
        require(not audit.get('llm_calls'), 'Recommendation mode requires a local non-generative planner',
                'RECOMMENDATION_PLANNER_CALLED_LLM')
        base = self._base(request)
        base['materials'] = dict(sources=deepcopy(material['sources']),
            warnings=list(material['warnings']), requires_review=material['requires_review'],
            context_chars=len(material['context_text']),
            extracted_text_chars=material.get('extracted_text_chars',sum(s.get('text_chars',0) for s in material['sources'])),
            context_policy='full_extracted_context_for_each_task',
            interpretation='extracted source text; visual understanding is not verified')
        from syh.src.reference_forecast import reference_forecast
        base['forecast'], direct_predictions = reference_forecast(request,analysis,material,
            self.models,self.policy.minimum_quality,self.predict_tokens,self.public_quality)
        if material['requires_review']:
            return dict(base, status='needs_review', planning_audit=deepcopy(audit),
                routes=[], recommendations=[], missing_routes=3,
                risk_codes=['MATERIAL_REQUIRES_REVIEW'], recommended_route=None,
                notes=['材料已解析，但存在扫描页、图像理解或公式缓存等未验证内容；请复核来源。没有执行最终任务。'])
        if audit.get('status') != 'ok' or analysis.get('plan') is None:
            return dict(base,status=audit.get('status','needs_review'),planning_audit=deepcopy(audit),
                        routes=[],recommendations=[],missing_routes=3,risk_codes=['TASK_PLAN_REQUIRES_REVIEW'],
                        recommended_route=None,notes=['任务计划待复核；已提供整段任务的 Direct 参考预测，不代表拆分或质量已通过审核。'])
        plan = deepcopy(analysis['plan'])
        require(plan.get('request_id')==request['request_id'],'Task plan identity mismatch')
        # Reference models are assignable only within this isolated scenario;
        # no underlying catalog or execution-service availability is changed.
        reference = deepcopy(self.models)
        for model in reference:model['callable']=True
        candidates = dict(schema_version='1.0',request_id=request['request_id'],eligible_models={},rejected=[])
        constraints = dict(request['constraints'],minimum_quality=self.policy.minimum_quality,allow_unknown_quality=False)
        for task in [plan['direct_task']]+plan['subtasks']:
            sid=task['subtask_id']; candidates['eligible_models'][sid]=[]
            for model in reference:
                ok,reason=conservative_feasible(task,model,constraints)
                if ok:candidates['eligible_models'][sid].append(model['model_id'])
                else:candidates['rejected'].append(dict(subtask_id=sid,model_id=model['model_id'],reason_code=reason))
        prediction_plan = deepcopy(plan)
        prediction_plan['_material_context'] = material['context_text']
        # The independent surface already ran Direct for every trained ID. Reuse
        # those rows only when the exact Direct instruction matches; predict
        # approved Split steps separately, preserving the optimizer's exact matrix.
        cached_direct = plan['direct_task']['instruction']==request['original_prompt']
        remaining=deepcopy(candidates)
        if cached_direct:remaining['eligible_models']['DIRECT']=[]
        if any(remaining['eligible_models'].values()):
            predictions = self.predict_tokens(prediction_plan,remaining,deepcopy(request['generation']))
        else:
            predictions = dict(schema_version='1.0',request_id=request['request_id'],
                predictor_version=direct_predictions['predictor_version'],predictions=[],
                estimation_metadata=deepcopy(direct_predictions.get('estimation_metadata',{})))
        if cached_direct:
            predictions['predictions'] += [deepcopy(r) for r in direct_predictions['predictions']
                if r['model_id'] in candidates['eligible_models']['DIRECT']]
        view = rank_routes(request,plan,candidates,predictions,reference,policy=self.policy)
        view.update(base)
        view.update(task_plan=plan,planning_audit=deepcopy(audit),
                    scope='given_task_plan_and_historical_reference_candidates',
                    forecast_metadata=deepcopy(predictions.get('estimation_metadata',{})))
        selected=view['routes'][0] if view['routes'] else None
        view['recommended_route']=selected
        # A counterfactual is a second forecast, never an observed execution.
        direct_request=deepcopy(request);direct_request['constraints']['allow_split']=False
        direct_view=rank_routes(direct_request,plan,candidates,predictions,reference,
                               policy=self.policy,_profiles=False)
        direct=direct_view['routes'][0] if direct_view['routes'] else None
        view['direct_reference']=direct
        baseline=direct['estimated_total_tokens'] if direct else None
        view['predicted_token_saving_rate_vs_direct']=(
            (baseline-selected['estimated_total_tokens'])/baseline if baseline and selected else None)
        view['comparison_basis']='best_feasible_direct_under_same_preference_and_reference_scenario'
        view['risk_codes']=['UNOBSERVED_EXECUTION','UNCALIBRATED_NEW_TASK']
        cap=request['generation']['max_output_tokens']
        if selected and any(step['output_tokens_est']>cap for step in selected['steps']):
            view['risk_codes'].append('OUTPUT_CAP_BELOW_FORECAST')
            view['status']='needs_review'
        displayed = view['routes'] + [r['route'] for r in view.get('recommendations',[]) if r.get('route')]
        if direct:
            displayed.append(direct)
        for route in displayed:
            route['execution_available']=False
            route['output_cap_risk']=any(step['output_tokens_est']>cap for step in route['steps'])
            prediction_map = {(p['subtask_id'],p['model_id']):p for p in predictions['predictions']}
            for step in route['steps']:
                row = prediction_map[(step['subtask_id'],step['model_id'])]
                if 'calibration' in row:
                    step['calibration'] = deepcopy(row['calibration'])
                    step['raw_output_tokens_est'] = row['raw_output_tokens_est']
        view['notes']=[
            '本页只提供执行前方案，不执行推荐的模型任务；实际 Token、实际费用、最终质量和真实节省均未知。',
            '可分配的是历史参考型号，不表示这些型号当前可调用、已部署或已验证相同量化版本。',
            '输入长度与未来上下文为近似；历史误差校正和参考误差范围不构成该请求的覆盖率保证。',
            '历史能力分、历史价格和实验上下文限制仅用于情景分析；不能保证新任务答案质量。',
            '生成温度、thinking 模式和输出上限尚未与历史训练条件逐项校准；超出输出上限的预测需复核。',
            '不读取新任务的执行结果；历史测试答案不会被用来选择本次方案。']+view['notes']
        return view
