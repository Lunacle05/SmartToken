"""User-facing routing view; upstream V1.0 contracts stay unchanged."""
from copy import deepcopy
from syh.src.contracts import topological
from syh.src.optimizer.costs import CostPolicy, usd
from syh.src.optimizer.solver import assign_models, conservative_feasible
from syh.src.optimizer.objectives import allocation_key, efficiency


def rank_routes(request, plan, candidates, predictions, models, *, policy=None,
                is_feasible=conservative_feasible, _profiles=True):
    policy = policy or CostPolicy()
    allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                request=request, policy=policy, is_feasible=is_feasible, top_k=3)
    catalog = {m['model_id']: m for m in models}
    preds = {(p['subtask_id'], p['model_id']): p for p in predictions['predictions']}
    ranked = [(row, best) for row in allocations for best in row.get('ranked', [])]
    ranked.sort(key=lambda item: allocation_key(*item))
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
            for dim in task['dimensions']:
                score, threshold = model['quality_scores'].get(dim), policy.minimum_quality.get(dim)
                known = score is not None and threshold is not None and bool(model.get('quality_source'))
                unknown |= not known
                evidence.append(dict(dimension=dim, score=score, minimum=threshold,
                                     source=model.get('quality_source'), configured_evidence_complete=known))
            steps.append(dict(subtask_id=sid, model_id=mid, provider=model['provider'],
                              function=task['instruction'], dimensions=task['dimensions'],
                              depends_on=task['depends_on'], input_refs=task['input_refs'],
                              input_tokens_est=pred['input_tokens_est'] + extra,
                              output_tokens_est=pred['output_tokens_est'],
                              base_task_cost_est_usd=float(best['task_costs'][sid]),
                              context_cost_est_usd=float(usd(extra, 0, model)), quality_evidence=evidence))
        auxiliary = [dict(role=role, model_id=extra.model_id, input_tokens_est=extra.input_tokens,
                          output_tokens_est=extra.output_tokens,
                          cost_est_usd=float(usd(extra.input_tokens, extra.output_tokens, catalog[extra.model_id])))
                     for role, extra in [('planner', policy.planner),
                         ('merge', policy.merge if row['plan_type'] == 'split' else None)] if extra]
        ratio, ratio_status = efficiency(best['total'], best.get('quality'))
        token_ratio, token_ratio_status = efficiency(best['token_tally']['total'], best.get('quality'))
        routes.append(dict(rank=rank, label=('当前偏好推荐' if policy.quality_mode else '最低预计费用') if rank == 1 else f'备选 {rank}',
                           plan_type=row['plan_type'], steps=steps,
                           auxiliary_calls=auxiliary,
                           estimated_total_cost_usd=float(best['total']),
                           estimated_total_tokens=best['token_tally']['total'],
                           token_breakdown=deepcopy(best['token_tally']),
                           quality_per_token=token_ratio, token_efficiency_status=token_ratio_status,
                           overhead_cost_est_usd=float(best['overhead']),
                           estimated_quality=float(best['quality']) if best.get('quality') is not None else None,
                           quality_definition=policy.quality_mode,
                           quality_per_usd=ratio, efficiency_status=ratio_status,
                           quality_evidence_status='incomplete' if unknown else 'configured',
                           answer_quality_verified=False))
    view = dict(routing_view_version='1.0', request_id=request['request_id'],
                objective=policy.objective,
                status='ready' if routes else 'infeasible', requested_routes=3, routes=routes,
                missing_routes=3-len(routes),
                ranking=request['constraints']['quality_priority'] if policy.quality_mode else 'full_predicted_usd_then_direct_then_model_ids',
                scope='given_task_plan_and_callable_candidates',
                quality_priority=request['constraints']['quality_priority'],
                quality_priority_differentiated=bool(policy.quality_mode),
                callable_model_count=sum(m['callable'] for m in models),
                data_mode='mock' if models and all(m['provider']=='mock' for m in models) else 'configured',
                predictor_version=predictions['predictor_version'],
                candidate_rejections=deepcopy(candidates.get('rejected', [])),
                rejections=[dict(plan_type=a['plan_type'], reasons=a['reasons']) for a in allocations],
                notes=['仅比较上游提供的 Direct 和 Split 拆分及候选模型；费用包含配置的规划、汇总、上下文和重试。',
                       ('省钱最小化完整费用；均衡最大化质量/完整费用；质量优先在预算内最大化质量。' if policy.quality_mode else '质量取舍策略未配置，当前仅按预计费用排序。'),
                       '配置的路径质量代理为各步骤所需能力历史分的最小值，不是最终答案正确率。',
                       '能力分数为历史参考；路径通过约束不代表本次回答已经验证正确。',
                       '本地零 Token 单价不含 GPU 租金；同价时优先 Direct。',
                       '费用是预测值；执行前按实际输入和输出上限预留预算，届时仍可能因预算不足而停止。',
                       '不足三条时显示实际可行数量；depends_on 表示依赖，列表顺序不表示独立任务必须串联。'])
    if policy.objective == 'total_tokens':
        view['ranking'] = request['constraints']['quality_priority'] if policy.quality_mode else 'full_predicted_tokens_then_direct_then_model_ids'
        view['notes'] = [
            '当前目标为完整流程预计 Token；USD 预算仍独立约束，不把 Token 减少等同费用或 GPU 时间减少。',
            ('节省优先最小化 Token；均衡最大化历史质量代理/Token；质量优先先最大化代理再最小化 Token。'
             if policy.quality_mode else '质量取舍策略未配置，质量偏好不参与排序；当前仅最小化预计 Token。'),
            '总量包含输入、输出、上游上下文、已配置规划/汇总和重试预留；预留不代表实际发生。',
            '跨模型上下文采用同 Token 数近似，尚无实际文本用于下游 tokenizer 重计数。',
            '质量代理是各步骤能力分的最小值，不是最终成功概率；仅在给定方案和候选中比较。']
        if not policy.quality_mode:
            for route in routes:
                if route['rank'] == 1:
                    route['label'] = '最低预计 Token'
    if _profiles and policy.quality_mode:
        recommendations, seen = [], {}
        for priority, label in [('cost_first','省钱推荐'),('balanced','均衡推荐'),('quality_first','质量推荐')]:
            if policy.objective == 'total_tokens' and priority == 'cost_first':
                label = '节省 Token 推荐'
            other_request = deepcopy(request)
            other_request['constraints']['quality_priority'] = priority
            result = view if priority == request['constraints']['quality_priority'] else rank_routes(
                other_request, plan, candidates, predictions, models, policy=policy,
                is_feasible=is_feasible, _profiles=False)
            route = result['routes'][0] if result['routes'] else None
            identity = (route['plan_type'], tuple((s['subtask_id'],s['model_id']) for s in route['steps'])) if route else None
            same_as = seen.get(identity) if route else None
            if route: seen.setdefault(identity, priority)
            recommendations.append(dict(preference=priority, label=label, route=route,
                                        same_as=same_as, status='ready' if route else 'infeasible'))
        view['recommendations'] = recommendations
    return view
