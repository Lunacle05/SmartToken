"""Independent bounded exhaustive reference with synthetic constraints and DAGs.

The reference deliberately does not call solver feasibility or cost helpers.
"""
from copy import deepcopy
from decimal import Decimal
from itertools import product
import random
import unittest
from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan

ORACLE_CASES = 90


class ConstrainedOracleTests(unittest.TestCase):
    def test_two_to_four_steps_match_independent_reference(self):
        rng = random.Random(20261104)
        dimensions = ['math', 'coding', 'reasoning']
        for case in range(ORACLE_CASES):
            with self.subTest(case=case):
                request, plan, catalog, candidates, predictions = [load(s) for s in ('01_', '02_', '03_', '04_', '05_')]
                request['generation']['max_output_tokens'] = rng.randint(50, 400)
                request['constraints']['allow_split'] = case % 11 != 0
                request['constraints']['max_subtasks'] = rng.randint(2, 4)
                catalog.append(deepcopy(catalog[-1])); catalog[-1]['model_id'] = 'demo-model-c'
                for model in catalog:
                    model['callable'] = rng.random() > .1
                    model['context_window_tokens'] = rng.randint(200, 1400)
                    model['pricing'] = dict(input_usd_per_1m=rng.randint(0, 20)/10, output_usd_per_1m=rng.randint(0, 40)/10)
                    model['quality_source'] = 'synthetic-oracle-scale'
                    model['quality_scores'] = {d: rng.choice([None, .5, .7, .9]) for d in dimensions}
                model_map = {m['model_id']: m for m in catalog}
                policy = CostPolicy(max_retries=case % 3, input_includes_context=case % 2 == 0,
                                    allow_unknown_quality=case % 4 == 0, minimum_quality={d:.6 for d in dimensions})
                if case % 3 == 0: policy.planner = ExtraCall('demo-model-a', 30, 40)
                if case % 4 != 0: policy.merge = ExtraCall('demo-model-b', 50, 60)
                plan['subtasks'] = []
                for i in range(2 + case % 3):
                    deps = [f'T{j+1}' for j in range(i) if rng.random() < .6]
                    plan['subtasks'].append(dict(subtask_id=f'T{i+1}', instruction='Synthetic oracle step',
                        dimensions=[rng.choice(dimensions)], depends_on=deps,
                        input_refs=['original_prompt'] + [f'{d}.output' for d in deps], output_type='text'))
                plan['direct_task']['dimensions'] = dimensions
                plan['direct_task'].pop('dimension_confidence', None)
                tasks = [plan['direct_task']] + plan['subtasks']
                candidates['eligible_models'] = {t['subtask_id']:[m['model_id'] for m in catalog if rng.random() > .15] for t in tasks}
                predictions['predictions'] = [dict(subtask_id=sid, model_id=mid,
                    input_tokens_est=rng.randint(10, 250), output_tokens_est=rng.randint(10, 300))
                    for sid, mids in candidates['eligible_models'].items() for mid in mids]
                predicted = {(p['subtask_id'], p['model_id']):p for p in predictions['predictions']}
                def price(mid, n_in, n_out):
                    p = model_map[mid]['pricing']
                    return (Decimal(n_in)*Decimal(str(p['input_usd_per_1m'])) + Decimal(n_out)*Decimal(str(p['output_usd_per_1m']))) / 1000000
                possible = []
                for kind, selected_tasks in [('direct', [plan['direct_task']]), ('split', plan['subtasks'])]:
                    if kind == 'split' and (not request['constraints']['allow_split'] or len(selected_tasks) > request['constraints']['max_subtasks']):
                        continue
                    extras = [x for x in (policy.planner, policy.merge if kind == 'split' else None) if x]
                    if any(not model_map[x.model_id]['callable'] or x.input_tokens+x.output_tokens > model_map[x.model_id]['context_window_tokens'] for x in extras):
                        continue
                    for selected in product(*(candidates['eligible_models'][t['subtask_id']] for t in selected_tasks)):
                        assignment = dict(zip((t['subtask_id'] for t in selected_tasks), selected))
                        base, transfer, valid = Decimal(0), Decimal(0), True
                        for task, mid in zip(selected_tasks, selected):
                            model = model_map[mid]; p = predicted[task['subtask_id'], mid]
                            if not model['callable']: valid = False
                            for d in task['dimensions']:
                                score = model['quality_scores'][d]
                                if (score is None and not policy.allow_unknown_quality) or (score is not None and score < .6): valid = False
                            context = 0 if policy.input_includes_context else sum(predicted[ref[:-7], assignment[ref[:-7]]]['output_tokens_est'] for ref in task['input_refs'] if ref.endswith('.output'))
                            if p['input_tokens_est'] + context + max(p['output_tokens_est'], request['generation']['max_output_tokens']) > model['context_window_tokens']: valid = False
                            base += price(mid, p['input_tokens_est'], p['output_tokens_est'])
                            transfer += price(mid, context, 0)
                        if not valid: continue
                        planner = price(policy.planner.model_id, policy.planner.input_tokens, policy.planner.output_tokens) if policy.planner else Decimal(0)
                        merge = price(policy.merge.model_id, policy.merge.input_tokens, policy.merge.output_tokens) if kind == 'split' and policy.merge else Decimal(0)
                        total = planner + (base+transfer+merge)*(1+policy.max_retries)
                        possible.append((total, kind != 'direct', tuple(selected), assignment, total-base))
                # Include tight budgets as well as empty feasible sets.
                request['constraints']['budget_usd'] = float(min(x[0] for x in possible)) if possible and case % 5 == 0 else rng.randint(1, 100)/10000
                eligible = [x for x in possible if x[0] <= Decimal(str(request['constraints']['budget_usd']))]
                decision = choose_execution_plan(request, assign_models(plan, candidates, predictions,
                    request['constraints'], catalog, request=request, policy=policy))
                self.assertEqual(decision['status'], 'feasible' if eligible else 'infeasible')
                if eligible:
                    expected = min(eligible, key=lambda x: x[:3])
                    self.assertEqual(decision['selected_plan'], 'split' if expected[1] else 'direct')
                    self.assertEqual({a['subtask_id']:a['model_id'] for a in decision['assignments']}, expected[3])
                    self.assertAlmostEqual(decision['estimated_total_cost_usd'], float(expected[0]), places=12)
                    self.assertAlmostEqual(decision['overhead_cost_est_usd'], float(expected[4]), places=12)
                # Independently enumerate all feasible allocations, then compare
                # the complete top-three ordering, not only the first winner.
                ranked_allocations = assign_models(plan, candidates, predictions,
                    request['constraints'], catalog, request=request, policy=policy, top_k=3)
                actual = sorted((b['total'], a['plan_type'] != 'direct', b['key'][1], b['assignment'])
                                for a in ranked_allocations for b in a.get('ranked', []))[:3]
                expected_top = sorted(eligible, key=lambda x: x[:3])[:3]
                self.assertEqual(actual, [x[:4] for x in expected_top])


if __name__ == '__main__':
    unittest.main()
