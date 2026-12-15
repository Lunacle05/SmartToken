"""User-facing routing view; upstream V1.0 contracts stay unchanged."""
from copy import deepcopy
from optimization.src.contracts import topological
from optimization.src.optimizer.costs import CostPolicy, usd
from optimization.src.optimizer.solver import assign_models, conservative_feasible
from optimization.src.optimizer.objectives import efficiency
from optimization.src.optimizer.selection_policy import selection_key, structural_preference
from optimization.src.optimizer.dimension_policy import quality_dimensions, NONBLOCKING_QUALITY_DIMENSIONS


def rank_routes(request, plan, candidates, predictions, models, *, policy=None,
                is_feasible=conservative_feasible, _profiles=True):
    policy = policy or CostPolicy()
    quality_active = bool(policy.quality_mode) and all(
        quality_dimensions(task) for task in [plan['direct_task'], *plan['subtasks']]
    )
    allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                request=request, policy=policy, is_feasible=is_feasible, top_k=3)
    catalog = {m['model_id']: m for m in models}
    # Local/course models can have zero API fees while still consuming hardware.
    # This is an unknown total operating cost, NOT a verified $0 bill.
    callable_models = [m for m in models if m['callable']]
    cost_basis = 'local_compute_unpriced' if callable_models and all(
        m['provider'] in ('local_ollama', 'course_mock') and
        m['pricing']['input_usd_per_1m'] == 0 and
        m['pricing']['output_usd_per_1m'] == 0 for m in callable_models
    ) else 'configured_token_pricing'
    preds = {(p['subtask_id'], p['model_id']): p for p in predictions['predictions']}
    ranked = [(row, best) for row in allocations for best in row.get('ranked', [])]
    ranked.sort(key=lambda item: selection_key(request, *item, plan))
    routes = []
    for rank, (row, best) in enumerate(ranked[:3], 1):
        tasks = [plan['direct_task']] if row['plan_type'] == 'direct' else topological(plan['subtasks'])
        steps, unknown = [], False
        for task in tasks:
            sid = task['subtask_id']
            mid = best['assignment'][sid]
            model, pred = catalog[mid], preds[sid, mid]
            extra = 0 if policy.input_includes_context else sum(
                preds[ref[:-7], best['assignment'][ref[:-7]]]['output_tokens_est']
                for ref in task['input_refs'] if ref.endswith('.output'))
            evidence = []
            # Zero labels have no dimension-based quality evidence.
            active_dimensions = quality_dimensions(task)
            if not active_dimensions:
                unknown = True
            for dim in task['dimensions']:
                active = dim not in NONBLOCKING_QUALITY_DIMENSIONS
                score, threshold = model['quality_scores'].get(dim), policy.minimum_quality.get(dim)
                known = score is not None and threshold is not None and bool(model.get('quality_source'))
                if active:
                    unknown |= not known
                evidence.append(dict(dimension=dim, score=score, minimum=threshold,
                                     source=model.get('quality_source'), configured_evidence_complete=known,
                                     used_for_routing=active))
            steps.append(dict(subtask_id=sid, model_id=mid, provider=model['provider'],
                              function=task['instruction'], dimensions=task['dimensions'],
                              quality_unscored=not bool(active_dimensions),
                              depends_on=task['depends_on'], input_refs=task['input_refs'],
                              input_tokens_est=pred['input_tokens_est'] + extra,
                              output_tokens_est=pred['output_tokens_est'],
                              base_task_cost_est_usd=float(best['task_costs'][sid]),
                              context_cost_est_usd=float(usd(extra, 0, model)), quality_evidence=evidence))
        # The selected allocation may be local/unpriced even when other
        # callable candidates in this catalog have provider token prices.
        selected_models = [catalog[mid] for mid in best['assignment'].values()]
        route_cost_basis = 'local_compute_unpriced' if selected_models and all(
            m['provider'] in ('local_ollama', 'course_mock') and
            m['pricing']['input_usd_per_1m'] == 0 and
            m['pricing']['output_usd_per_1m'] == 0 for m in selected_models
        ) else 'configured_token_pricing'
        auxiliary = [dict(role=role, model_id=extra.model_id, input_tokens_est=extra.input_tokens,
                          output_tokens_est=extra.output_tokens,
                          cost_est_usd=float(usd(extra.input_tokens, extra.output_tokens, catalog[extra.model_id])))
                     for role, extra in [('planner', policy.planner),
                         ('merge', policy.merge if row['plan_type'] == 'split' else None)] if extra]
        ratio, ratio_status = efficiency(best['total'], best.get('quality'))
        routes.append(dict(cost_basis=route_cost_basis, rank=rank, label=('当前偏好推荐' if quality_active else '最低预计费用') if rank == 1 else f'备选 {rank}',
                           plan_type=row['plan_type'], steps=steps,
                           auxiliary_calls=auxiliary,
                           estimated_total_cost_usd=float(best['total']),
                           overhead_cost_est_usd=float(best['overhead']),
                           estimated_quality=float(best['quality']) if best.get('quality') is not None else None,
                           quality_definition=policy.quality_mode if quality_active else None,
                           quality_per_usd=ratio, efficiency_status=ratio_status,
                           quality_evidence_status='incomplete' if unknown else 'configured',
                           answer_quality_verified=False))
    # Read-only TaskPlan projection. A route is an optimized allocation, not
    # necessarily the LY split proposal. Show the actual dependency graph even
    # when every allocation is infeasible. Never infer edges from order.
    def plan_step(task):
        return {field: deepcopy(task.get(field)) for field in
                ('subtask_id', 'instruction', 'dimensions', 'dimension_confidence',
                 'depends_on', 'input_refs', 'output_type') if field in task}

    plan_snapshot = dict(schema_version='1.0', request_id=request['request_id'],
                         direct_task=plan_step(plan['direct_task']),
                         subtasks=[plan_step(task) for task in plan['subtasks']])
    view = dict(routing_view_version='1.0', request_id=request['request_id'], cost_basis=cost_basis,
                task_plan=plan_snapshot,
                status='ready' if routes else 'infeasible', requested_routes=3, routes=routes,
                missing_routes=3-len(routes),
                ranking=request['constraints']['quality_priority'] if quality_active else
                ('explicit_workflow_structure_then_cost' if structural_preference(request, plan) else 'full_predicted_usd_then_direct_then_model_ids'),
                scope='given_task_plan_and_callable_candidates',
                quality_priority=request['constraints']['quality_priority'],
                quality_priority_differentiated=quality_active,
                structure_priority_differentiated=structural_preference(request,plan),
                callable_model_count=sum(m['callable'] for m in models),
                data_mode='mock' if models and all(m['provider']=='mock' for m in models) else 'configured',
                predictor_version=predictions['predictor_version'],
                candidate_rejections=deepcopy(candidates.get('rejected', [])),
                rejections=[dict(plan_type=a['plan_type'], reasons=a['reasons']) for a in allocations],
                notes=['仅比较上游提供的 Direct 和 Split 拆分及候选模型；费用包含配置的规划、汇总、上下文和重试。',
                       ('省钱最小化完整费用；均衡最大化质量/完整费用；质量优先在预算内最大化质量。' if quality_active else
                        '有未分类/质量未知任务，或未配置可比较的质量依据；当前只按预计费用排序，不声称满足质量偏好。'),
                       '配置的路径质量代理仅使用硬约束维度；instruction_following 为辅助信息，不参与门槛与质量排序。',
                       '配置的路径质量代理为各步骤所需能力历史分的最小值，不是最终答案正确率。',
                       '能力分数为历史参考；路径通过约束不代表本次回答已经验证正确。',
                       '本地零 Token 单价不含 GPU 租金；同价时优先 Direct。',
                       '费用是预测值；执行前按实际输入和输出上限预留预算，届时仍可能因预算不足而停止。',
                       '不足三条时显示实际可行数量；depends_on 表示依赖，列表顺序不表示独立任务必须串联。'])
    if _profiles:
        recommendations, seen = [], {}
        for priority, label in [('cost_first','省钱推荐'),('balanced','均衡推荐'),('quality_first','质量推荐')]:
            other_request = deepcopy(request)
            other_request['constraints']['quality_priority'] = priority
            # Without complete historical quality evidence all preferences use
            # the SAME cost order; do not present them as three different optima.
            result = view if (priority == request['constraints']['quality_priority'] or
                              not (quality_active or (plan.get('subtasks') and
                              structural_preference({**request,'constraints':{**request['constraints'],'quality_priority':'balanced'}},plan)))) else rank_routes(
                other_request, plan, candidates, predictions, models, policy=policy,
                is_feasible=is_feasible, _profiles=False)
            route = result['routes'][0] if result['routes'] else None
            identity = (route['plan_type'], tuple((s['subtask_id'],s['model_id']) for s in route['steps'])) if route else None
            same_as = seen.get(identity) if route else None
            if route: seen.setdefault(identity, priority)
            recommendations.append(dict(preference=priority, label=label, route=route,
                                        routes=deepcopy(result['routes']),
                                        same_as=same_as, status='ready' if route else 'infeasible'))
        view['recommendations'] = recommendations
    return view
