from math import prod
from copy import deepcopy
from decimal import Decimal
from heapq import heappop, heappush
from optimization.src.contracts import validate_inputs, require, topological
from optimization.src.optimizer.costs import CostPolicy, estimate_workflow, validate_policy, overhead_feasible, usd
from optimization.src.optimizer.objectives import task_quality, objective_prefix
from optimization.src.optimizer.dimension_policy import quality_dimensions


def required_capabilities(subtask, model):
    """Runner capabilities cannot be relaxed by a quality-policy callback."""
    if not model['callable']:
        return False, 'UNAVAILABLE'
    if 'text' not in model['input_modalities'] or 'multimodal' in subtask['dimensions']:
        return False, 'UNSUPPORTED_MODALITY'
    if 'agents' in subtask['dimensions'] and not model['supports_tools']:
        return False, 'UNSUPPORTED_TOOLS'
    return True, 'supported'


def conservative_feasible(subtask, model, constraints):
    """Replaceable YJR quality boundary; unknown quality fails closed outside Mock."""
    ok, why = required_capabilities(subtask, model)
    if not ok:
        return ok, why
    for dim in quality_dimensions(subtask):
        score = model['quality_scores'].get(dim)
        threshold = constraints['minimum_quality'].get(dim)
        if score is None or not model.get('quality_source') or threshold is None:
            if not constraints['allow_unknown_quality']:
                return False, 'QUALITY_UNKNOWN'
        elif score < threshold:
            return False, 'QUALITY_RULE_FAILED'
    return True, 'eligible; quality evidence may be unknown'


def assign_models(task_plan, candidates, predictions, constraints, costs,
                  *, request, policy=None, is_feasible=conservative_feasible, diagnostics=None, top_k=1):
    """Exact separable minimization or branch-and-bound for V1 2..4 tasks.

    diagnostics is an optional local measurement sink, never an upstream field.
    """
    policy = policy or CostPolicy()
    require(type(top_k) is int and 1 <= top_k <= 3, 'top_k must be 1..3')
    validate_inputs(request, task_plan, candidates, predictions, costs)
    require(constraints == request['constraints'], 'constraints mismatch')
    validate_policy(policy, costs)
    if diagnostics is not None:
        require(isinstance(diagnostics, dict), 'diagnostics must be a dict')
        diagnostics.clear()
    models = {m['model_id']: m for m in costs}
    preds = {(p['subtask_id'], p['model_id']): p for p in predictions['predictions']}
    # When any required task has no positive 8D labels, no comparable
    # bottleneck-quality score exists across Direct and Split.  Rank BOTH
    # alternatives by estimated cost, without fabricating a quality score.
    # Hard callability, tool/modality, context and budget rules still apply.
    quality_mode_active = bool(policy.quality_mode) and all(
        quality_dimensions(t) for t in [task_plan['direct_task'], *task_plan['subtasks']]
    )
    allocations = []
    for plan_type, tasks in [('direct', [task_plan['direct_task']]), ('split', task_plan['subtasks'])]:
        tasks = sorted(tasks, key=lambda t: t['subtask_id'])
        reasons, best, ranked = set(), None, []
        stats = dict(algorithm='not_searched', cartesian_combinations=0, visited_nodes=0,
                     complete_allocations=0, pruned_budget=0, pruned_bound=0, pruned_context=0, pruned_tie=0)
        if diagnostics is not None:
            diagnostics[plan_type] = stats
        if plan_type == 'split' and (not constraints['allow_split'] or not 2 <= len(tasks) <= constraints['max_subtasks']):
            allocations.append(dict(plan_type=plan_type, best=None, reasons=['SPLIT_DISABLED_OR_INVALID_SIZE']))
            continue
        if not overhead_feasible(policy.planner, models) or (plan_type == 'split' and not overhead_feasible(policy.merge, models)):
            allocations.append(dict(plan_type=plan_type, best=None, reasons=['OVERHEAD_MODEL_UNAVAILABLE_OR_CONTEXT_TOO_SMALL']))
            continue
        pools, base_costs, qualities = {}, {}, {}
        for task in tasks:
            sid, pool = task['subtask_id'], []
            for mid in candidates['eligible_models'][sid]:
                ok, why = required_capabilities(task, models[mid])
                if ok:
                    ok, why = is_feasible(deepcopy(task), deepcopy(models[mid]), deepcopy(dict(constraints, minimum_quality=policy.minimum_quality, allow_unknown_quality=policy.allow_unknown_quality)))
                    require(type(ok) is bool and isinstance(why, str), 'is_feasible must return (bool, reason)')
                p = preds[sid, mid]
                if quality_mode_active:
                    qualities[sid, mid] = task_quality(task, models[mid], policy)
                    if qualities[sid, mid] is None:
                        ok, why = False, 'QUALITY_OBJECTIVE_EVIDENCE_UNAVAILABLE'
                # Reserve the actual configured generation cap, not predicted output alone.
                if p['input_tokens_est'] + max(p['output_tokens_est'], request['generation']['max_output_tokens']) > models[mid]['context_window_tokens']:
                    ok, why = False, 'CONTEXT_TOO_SMALL'
                if ok:
                    pool.append(mid)
                else:
                    reasons.add(f'{sid}/{mid}: {why}')
            for mid in pool:
                p = preds[sid, mid]
                base_costs[sid, mid] = usd(p['input_tokens_est'], p['output_tokens_est'], models[mid])
            pools[sid] = sorted(pool, key=lambda mid: (base_costs[sid, mid], mid))
        stats['cartesian_combinations'] = prod(len(pools[t['subtask_id']]) for t in tasks)
        budget = Decimal(str(constraints['budget_usd']))

        def consider(assignment):
            nonlocal best
            stats['complete_allocations'] += 1
            task_costs, overhead, total = estimate_workflow(tasks, assignment, preds, models, policy, plan_type == 'split')
            if total > budget:
                stats['pruned_budget'] += 1
                reasons.add('BUDGET_EXCEEDED')
                return False
            key = total, tuple(assignment[t['subtask_id']] for t in tasks)
            quality = min(qualities[sid, mid] for sid, mid in assignment.items()) if quality_mode_active else None
            prefix = objective_prefix(total, quality, constraints['quality_priority'])
            if prefix is None:
                reasons.add('EFFICIENCY_UNDEFINED_ZERO_COST_ZERO_QUALITY')
                return False
            ranked.append(dict(key=key, assignment={t['subtask_id']: assignment[t['subtask_id']] for t in tasks},
                               task_costs=task_costs, overhead=overhead, total=total,
                               quality=quality, rank_key=(*prefix, key[1])))
            ranked.sort(key=lambda row: row['rank_key'])
            del ranked[top_k:]
            best = ranked[0]
            return True

        if stats['cartesian_combinations']:
            if policy.input_includes_context and not quality_mode_active:
                # Fixed overhead and a common positive retry multiplier leave
                # no cross-task term: individual minima are globally optimal.
                stats['algorithm'] = 'separable_exact'
                stats['visited_nodes'] = sum(len(pool) for pool in pools.values())
                # Enumerate only the k cheapest product states. Moving one index
                # increases (cost, canonical IDs), including exact-price ties.
                sids = [t['subtask_id'] for t in tasks]
                def state(indices):
                    mids = tuple(pools[sid][i] for sid, i in zip(sids, indices))
                    return sum((base_costs[sid, mid] for sid, mid in zip(sids, mids)), Decimal(0)), mids, indices
                initial = (0,) * len(sids)
                heap, seen = [state(initial)], {initial}
                while heap and len(ranked) < top_k:
                    _, mids, indices = heappop(heap)
                    if not consider(dict(zip(sids, mids))):  # remaining states cost at least as much
                        break
                    for i, sid in enumerate(sids):
                        if indices[i] + 1 < len(pools[sid]):
                            neighbor = indices[:i] + (indices[i] + 1,) + indices[i+1:]
                            if neighbor not in seen:
                                seen.add(neighbor)
                                heappush(heap, state(neighbor))
            else:
                stats['algorithm'] = 'branch_and_bound_objective_exact' if quality_mode_active else 'branch_and_bound_exact'
                ordered = topological(tasks)
                suffix = [Decimal(0)] * (len(ordered) + 1)
                for i in range(len(ordered) - 1, -1, -1):
                    sid = ordered[i]['subtask_id']
                    suffix[i] = suffix[i+1] + base_costs[sid, pools[sid][0]]
                planner = usd(policy.planner.input_tokens, policy.planner.output_tokens, models[policy.planner.model_id]) if policy.planner else Decimal(0)
                merge = usd(policy.merge.input_tokens, policy.merge.output_tokens, models[policy.merge.model_id]) if plan_type == 'split' and policy.merge else Decimal(0)
                repeats = 1 + policy.max_retries
                assignment = {}
                minimum_ids = {sid: min(pool) for sid, pool in pools.items()}
                minimum_output = {sid: min(preds[sid, mid]['output_tokens_est'] for mid in pool)
                                  for sid, pool in pools.items()}
                minimum_input_price = {sid: min(usd(1, 0, models[mid]) for mid in pool)
                                       for sid, pool in pools.items()}

                def search(index, partial):
                    stats['visited_nodes'] += 1
                    # For each future edge, use its known parent's output, or
                    # the minimum remaining output, times the cheapest input
                    # price at its target. Independent minima may not be jointly
                    # attainable, but cannot exceed any feasible transfer cost.
                    transfer_bound = Decimal(0)
                    for future in ([] if policy.input_includes_context else ordered[index:]):
                        sid = future['subtask_id']
                        for ref in future['input_refs']:
                            if ref.endswith('.output'):
                                parent = ref[:-7]
                                n = preds[parent, assignment[parent]]['output_tokens_est'] if parent in assignment else minimum_output[parent]
                                transfer_bound += n * minimum_input_price[sid]
                    lower = planner + (partial + suffix[index] + transfer_bound + merge) * repeats
                    if lower > budget:
                        stats['pruned_budget'] += 1
                        reasons.add('BUDGET_EXCEEDED')
                        return
                    boundary = ranked[-1] if len(ranked) == top_k else None
                    if quality_mode_active and boundary is not None:
                        # Independent upper bounds on future quality and lower
                        # bounds on cost remain optimistic even when coupled.
                        q_upper = min([qualities[sid, mid] for sid, mid in assignment.items()] +
                            [max(qualities[t['subtask_id'], mid] for mid in pools[t['subtask_id']]) for t in ordered[index:]])
                        prefix = objective_prefix(lower, q_upper, constraints['quality_priority'])
                        optimistic_ids = tuple(assignment.get(t['subtask_id'], minimum_ids[t['subtask_id']]) for t in tasks)
                        if prefix is not None and (*prefix, optimistic_ids) >= boundary['rank_key']:
                            stats['pruned_bound'] += 1
                            return
                    if not quality_mode_active and boundary is not None and lower > boundary['total']:
                        stats['pruned_bound'] += 1
                        return
                    if not quality_mode_active and boundary is not None and lower == boundary['total']:
                        optimistic_ids = tuple(assignment.get(t['subtask_id'], minimum_ids[t['subtask_id']]) for t in tasks)
                        if optimistic_ids >= boundary['key'][1]:
                            stats['pruned_tie'] += 1
                            return
                    if index == len(ordered):
                        consider(assignment)
                        return
                    task = ordered[index]
                    sid = task['subtask_id']
                    extra = 0 if policy.input_includes_context else sum(preds[ref[:-7], assignment[ref[:-7]]]['output_tokens_est'] for ref in task['input_refs'] if ref.endswith('.output'))
                    for mid in pools[sid]:
                        p = preds[sid, mid]
                        if p['input_tokens_est'] + extra + max(p['output_tokens_est'], request['generation']['max_output_tokens']) > models[mid]['context_window_tokens']:
                            stats['pruned_context'] += 1
                            reasons.add('CONTEXT_TOO_SMALL_WITH_TRANSFER')
                            continue
                        assignment[sid] = mid
                        search(index + 1, partial + base_costs[sid, mid] + usd(extra, 0, models[mid]))
                        del assignment[sid]

                search(0, Decimal(0))
        allocations.append(dict(plan_type=plan_type, best=best, reasons=sorted(reasons) or ([] if best else ['NO_ELIGIBLE_MODEL'])))
        if top_k > 1:
            allocations[-1]['ranked'] = ranked
    return allocations
