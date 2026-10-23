from itertools import product
from decimal import Decimal
from syh.src.contracts import validate_inputs, require
from syh.src.optimizer.costs import CostPolicy, estimate_workflow


def conservative_feasible(subtask, model, constraints):
    """Replaceable YJR boundary; unknown quality fails closed outside Mock."""
    if not model['callable']:
        return False, 'UNAVAILABLE'
    if 'text' not in model['input_modalities'] or 'multimodal' in subtask['dimensions']:
        return False, 'UNSUPPORTED_MODALITY'
    if 'agents' in subtask['dimensions'] and not model['supports_tools']:
        return False, 'UNSUPPORTED_TOOLS'
    for dim in subtask['dimensions']:
        score = model['quality_scores'].get(dim)
        threshold = constraints['minimum_quality'].get(dim)
        if score is None or not model.get('quality_source') or threshold is None:
            if not constraints['allow_unknown_quality']:
                return False, 'QUALITY_UNKNOWN'
        elif score < threshold:
            return False, 'QUALITY_RULE_FAILED'
    return True, 'eligible; quality evidence may be unknown'


def assign_models(task_plan, candidates, predictions, constraints, costs,
                  *, request, policy=None, is_feasible=conservative_feasible):
    """Exact enumeration for V1 2..4 tasks. costs is YJR's models.json list."""
    policy = policy or CostPolicy()
    validate_inputs(request, task_plan, candidates, predictions, costs)
    require(constraints == request['constraints'], 'constraints mismatch')
    require(type(policy.max_retries) is int and policy.max_retries >= 0, 'invalid retry policy')
    models = {m['model_id']: m for m in costs}
    for extra in (policy.planner, policy.merge):
        if extra:
            require(extra.model_id in models and models[extra.model_id]['callable'], 'invalid overhead model')
            require(type(extra.input_tokens) is int and extra.input_tokens >= 0 and type(extra.output_tokens) is int and extra.output_tokens >= 0, 'invalid overhead tokens')
    preds = {(p['subtask_id'], p['model_id']): p for p in predictions['predictions']}
    allocations = []
    for plan_type, tasks in [('direct', [task_plan['direct_task']]), ('split', task_plan['subtasks'])]:
        reasons, best = [], None
        if plan_type == 'split' and (not constraints['allow_split'] or not 2 <= len(tasks) <= constraints['max_subtasks']):
            allocations.append(dict(plan_type=plan_type, best=None, reasons=['SPLIT_DISABLED_OR_INVALID_SIZE']))
            continue
        pools = []
        for task in tasks:
            sid, pool = task['subtask_id'], []
            for mid in candidates['eligible_models'][sid]:
                ok, why = is_feasible(task, models[mid], dict(constraints, minimum_quality=policy.minimum_quality, allow_unknown_quality=policy.allow_unknown_quality))
                p = preds[sid, mid]
                # Reserve the actual configured generation cap, not predicted output alone.
                if p['input_tokens_est'] + max(p['output_tokens_est'], request['generation']['max_output_tokens']) > models[mid]['context_window_tokens']:
                    ok, why = False, 'CONTEXT_TOO_SMALL'
                if ok:
                    pool.append(mid)
                else:
                    reasons.append(f'{sid}/{mid}: {why}')
            pools.append(pool)
        for selected in product(*pools):
            assignment = dict(zip((t['subtask_id'] for t in tasks), selected))
            if not policy.input_includes_context:
                if any(preds[t['subtask_id'], assignment[t['subtask_id']]]['input_tokens_est'] +
                       sum(preds[r[:-7], assignment[r[:-7]]]['output_tokens_est'] for r in t['input_refs'] if r.endswith('.output')) +
                       request['generation']['max_output_tokens'] > models[assignment[t['subtask_id']]]['context_window_tokens'] for t in tasks):
                    reasons.append('CONTEXT_TOO_SMALL_WITH_TRANSFER')
                    continue
            task_costs, overhead, total = estimate_workflow(tasks, assignment, preds, models, policy, plan_type == 'split')
            if total > Decimal(str(constraints['budget_usd'])):
                reasons.append('BUDGET_EXCEEDED')
                continue
            key = total, tuple(selected)
            if best is None or key < best['key']:
                best = dict(key=key, assignment=assignment, task_costs=task_costs, overhead=overhead, total=total)
        allocations.append(dict(plan_type=plan_type, best=best, reasons=sorted(set(reasons)) or ([] if best else ['NO_ELIGIBLE_MODEL'])))
    return allocations
