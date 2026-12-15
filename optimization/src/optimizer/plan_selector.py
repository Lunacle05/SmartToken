from optimization.src.optimizer.selection_policy import selection_key, structural_preference


def choose_execution_plan(request, allocations, task_plan=None):
    comparison = []
    for allocation in allocations:
        b = allocation['best']
        row = dict(plan_type=allocation['plan_type'], estimated_total_cost_usd=float(b['total']) if b else None)
        if not b:
            row['reasons'] = allocation['reasons']
        comparison.append(row)
    feasible = [a for a in allocations if a['best']]
    base = dict(schema_version='1.0', request_id=request['request_id'], plan_comparison=comparison)
    if not feasible:
        return dict(base, status='infeasible', assignments=[], error=dict(code='NO_FEASIBLE_PLAN', message='No feasible allocation; see plan_comparison', stage='optimizer'))
    winner = min(feasible, key=lambda a: selection_key(request, a, a['best'], task_plan))
    best = winner['best']
    alternative = next((a for a in allocations if a is not winner), None)
    def money(value):
        return format(value, 'f')
    priority = request['constraints']['quality_priority']
    active = best.get('quality') is not None
    rationale = (f"{winner['plan_type']} selected by {priority}; bottleneck historical quality proxy {best['quality']}; full predicted cost {money(best['total'])} USD within budget {request['constraints']['budget_usd']} USD"
                 if active else f"{winner['plan_type']} has minimum full predicted cost {money(best['total'])} USD within budget {request['constraints']['budget_usd']} USD")
    if alternative is not None:
        if alternative['best'] is None:
            rationale += f"; {alternative['plan_type']} is infeasible"
        else:
            gap = alternative['best']['total'] - best['total']
            if active:
                rationale += f"; alternative {alternative['plan_type']} cost {money(alternative['best']['total'])} USD, quality proxy {alternative['best'].get('quality')}"
            else:
                rationale += (f"; cost difference vs {alternative['plan_type']}: {money(gap)} USD" if gap
                              else ('; equal cost, explicit structure selects Split' if winner['plan_type']=='split'
                                    else '; equal cost, Direct wins the tie'))
    if structural_preference(request, task_plan) and best.get('quality') is None and winner['plan_type'] == 'split':
        rationale += '; explicit multi-step structure favored feasible Split with unknown quality, not a quality-score claim'
    rationale += '; configured feasibility rules satisfied; predicted cost and quality evidence do not guarantee actual cost or final-answer quality'
    return dict(base, status='feasible', selected_plan=winner['plan_type'], assignments=[
        dict(subtask_id=sid, model_id=mid, estimated_task_cost_usd=float(best['task_costs'][sid]),
             selection_reason=f"{sid}/{mid}: base predicted task cost {money(best['task_costs'][sid])} USD; {rationale}")
        for sid, mid in best['assignment'].items()], overhead_cost_est_usd=float(best['overhead']), estimated_total_cost_usd=float(best['total']))
