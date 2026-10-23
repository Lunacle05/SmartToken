def choose_execution_plan(request, allocations):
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
    winner = min(feasible, key=lambda a: (a['best']['total'], a['plan_type'] != 'direct'))
    best = winner['best']
    return dict(base, status='feasible', selected_plan=winner['plan_type'], assignments=[
        dict(subtask_id=sid, model_id=mid, estimated_task_cost_usd=float(best['task_costs'][sid]),
             selection_reason='Minimum full workflow USD cost under configured feasibility rules; unknown quality is not a guarantee')
        for sid, mid in best['assignment'].items()], overhead_cost_est_usd=float(best['overhead']), estimated_total_cost_usd=float(best['total']))
