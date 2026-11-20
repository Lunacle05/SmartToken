"""User-facing routing view; upstream V1.0 contracts stay unchanged."""
from copy import deepcopy
from syh.src.contracts import topological
from syh.src.optimizer.costs import CostPolicy, usd
from syh.src.optimizer.solver import assign_models, conservative_feasible


def rank_routes(request, plan, candidates, predictions, models, *, policy=None,
                is_feasible=conservative_feasible):
    policy = policy or CostPolicy()
    allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                request=request, policy=policy, is_feasible=is_feasible, top_k=3)
    catalog = {m['model_id']: m for m in models}
    preds = {(p['subtask_id'], p['model_id']): p for p in predictions['predictions']}
    ranked = [(row, best) for row in allocations for best in row.get('ranked', [])]
    ranked.sort(key=lambda item: (item[1]['total'], item[0]['plan_type'] != 'direct', item[1]['key'][1]))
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
        routes.append(dict(rank=rank, label='最低预计费用' if rank == 1 else f'费用备选 {rank}',
                           plan_type=row['plan_type'], steps=steps,
                           auxiliary_calls=auxiliary,
                           estimated_total_cost_usd=float(best['total']),
                           overhead_cost_est_usd=float(best['overhead']),
                           quality_evidence_status='incomplete' if unknown else 'configured',
                           answer_quality_verified=False))
    return dict(routing_view_version='1.0', request_id=request['request_id'],
                status='ready' if routes else 'infeasible', requested_routes=3, routes=routes,
                missing_routes=3-len(routes),
                ranking='full_predicted_usd_then_direct_then_model_ids',
                scope='given_task_plan_and_callable_candidates',
                quality_priority=request['constraints']['quality_priority'],
                quality_priority_differentiated=False,
                callable_model_count=sum(m['callable'] for m in models),
                data_mode='mock' if models and all(m['provider']=='mock' for m in models) else 'configured',
                predictor_version=predictions['predictor_version'],
                candidate_rejections=deepcopy(candidates.get('rejected', [])),
                rejections=[dict(plan_type=a['plan_type'], reasons=a['reasons']) for a in allocations],
                notes=['仅比较上游提供的 Direct 和 Split 拆分及候选模型；费用包含配置的规划、汇总、上下文和重试。',
                       '路径按同一质量约束内的预计费用排名；三种质量偏好当前使用同一策略。',
                       '能力分数为历史参考；路径通过约束不代表本次回答已经验证正确。',
                       '本地零 Token 单价不含 GPU 租金；同价时优先 Direct。',
                       '费用是预测值；执行前按实际输入和输出上限预留预算，届时仍可能因预算不足而停止。',
                       '不足三条时显示实际可行数量；depends_on 表示依赖，列表顺序不表示独立任务必须串联。'])
