"""Hand-checkable optimizer walkthrough with an independent Decimal reference."""
import argparse
from copy import deepcopy
from decimal import Decimal
from itertools import product
import json
from pathlib import Path
from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan


def build_report():
    request, plan, models, candidates, predictions = [load(p) for p in ('01_', '02_', '03_', '04_', '05_')]
    catalog = {m['model_id']:m for m in models}
    matrix = {(p['subtask_id'], p['model_id']):p for p in predictions['predictions']}
    def price(mid, n_in, n_out):
        rates = catalog[mid]['pricing']
        return (Decimal(n_in)*Decimal(str(rates['input_usd_per_1m'])) +
                Decimal(n_out)*Decimal(str(rates['output_usd_per_1m']))) / 1000000
    policies = [('base', CostPolicy(allow_unknown_quality=True), .05, 'split', '.0019325'),
                ('all_overheads', CostPolicy(allow_unknown_quality=True, input_includes_context=False, max_retries=1,
                    planner=ExtraCall('demo-model-a', 100, 50), merge=ExtraCall('demo-model-a', 200, 100)), .05, 'split', '.004855'),
                ('merge_changes_winner', CostPolicy(allow_unknown_quality=True, merge=ExtraCall('demo-model-b', 500, 900)), .05, 'direct', '.0041'),
                ('budget_infeasible', CostPolicy(allow_unknown_quality=True), .0019, None, None)]
    examples = []
    for name, policy, budget, expected_plan, expected_total in policies:
        r = deepcopy(request); r['constraints']['budget_usd'] = budget
        rows = []
        for kind, tasks in [('direct', [plan['direct_task']]), ('split', plan['subtasks'])]:
            for chosen in product(*(candidates['eligible_models'][t['subtask_id']] for t in tasks)):
                allocation = dict(zip((t['subtask_id'] for t in tasks), chosen))
                base, context = Decimal(0), Decimal(0)
                for task in tasks:
                    sid = task['subtask_id']; mid = allocation[sid]; p = matrix[sid, mid]
                    base += price(mid, p['input_tokens_est'], p['output_tokens_est'])
                    if not policy.input_includes_context:
                        transferred = sum(matrix[ref[:-7], allocation[ref[:-7]]]['output_tokens_est']
                                          for ref in task['input_refs'] if ref.endswith('.output'))
                        context += price(mid, transferred, 0)
                planner = price(policy.planner.model_id, policy.planner.input_tokens, policy.planner.output_tokens) if policy.planner else Decimal(0)
                merge = price(policy.merge.model_id, policy.merge.input_tokens, policy.merge.output_tokens) if kind=='split' and policy.merge else Decimal(0)
                retry = (base+context+merge)*policy.max_retries
                total = base+context+planner+merge+retry
                rows.append(dict(plan=kind, assignment=allocation, base_usd=str(base), context_usd=str(context),
                                 planner_usd=str(planner), merge_usd=str(merge), retry_usd=str(retry), total_usd=str(total),
                                 within_budget=total <= Decimal(str(budget))))
        decision = choose_execution_plan(r, assign_models(plan, candidates, predictions, r['constraints'], models, request=r, policy=policy))
        feasible = [row for row in rows if row['within_budget']]
        winner = min(feasible, key=lambda row:(Decimal(row['total_usd']), row['plan']!='direct', tuple(row['assignment'].values()))) if feasible else None
        if decision.get('selected_plan') != expected_plan:
            raise AssertionError(f'{name}: unexpected selected plan')
        if winner:
            if Decimal(winner['total_usd']) != Decimal(expected_total) or decision['estimated_total_cost_usd'] != float(expected_total):
                raise AssertionError(f'{name}: manual total differs')
            if {a['subtask_id']:a['model_id'] for a in decision['assignments']} != winner['assignment']:
                raise AssertionError(f'{name}: assignment differs from full reference')
        elif decision['status'] != 'infeasible':
            raise AssertionError(f'{name}: expected infeasible')
        examples.append(dict(name=name, budget_usd=budget, independent_allocations=rows, decision=decision))
    return dict(passed=True, synthetic_only=True, real_llm_calls=0, examples=examples)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('syh/logs/walkthrough.json'))
    args = parser.parse_args(argv)
    report = build_report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    for case in report['examples']:
        d = case['decision']
        print(f"{case['name']}: {d.get('selected_plan', 'infeasible')}, USD {d.get('estimated_total_cost_usd')}")
    return 0


if __name__ == '__main__': raise SystemExit(main())
