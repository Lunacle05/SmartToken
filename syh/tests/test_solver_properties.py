"""Metamorphic checks independent of the solver's search implementation.

All data is synthetic and derived from the frozen fixture shapes. These checks
test optimization invariants, not model quality or measured provider savings.
"""
from copy import deepcopy
from decimal import Decimal
import random
import unittest

from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.optimizer.solver import assign_models


class SolverPropertyTests(unittest.TestCase):
    CASES = 12

    def cases(self):
        rng = random.Random(20261024)
        for index in range(self.CASES):
            request, plan, models, candidates, predictions = [
                load(prefix) for prefix in ('01_', '02_', '03_', '04_', '05_')
            ]
            request['constraints'].update(budget_usd=1, max_subtasks=4)
            request['generation']['max_output_tokens'] = 128
            mids = [model['model_id'] for model in models]
            template = deepcopy(plan['subtasks'][0])
            plan['subtasks'] = []
            for offset in range(2 + index % 3):
                task = deepcopy(template)
                task['subtask_id'] = f'T{offset + 1}'
                dependencies = [f'T{i + 1}' for i in range(offset)
                                if rng.choice((False, True))]
                task['depends_on'] = dependencies
                task['input_refs'] = ['original_prompt'] + [
                    f'{sid}.output' for sid in dependencies
                ]
                plan['subtasks'].append(task)
            sids = ['DIRECT'] + [t['subtask_id'] for t in plan['subtasks']]
            candidates['eligible_models'] = {sid: list(mids) for sid in sids}
            predictions['predictions'] = [
                dict(subtask_id=sid, model_id=mid,
                     input_tokens_est=rng.randrange(20, 501),
                     output_tokens_est=rng.randrange(20, 801))
                for sid in sids for mid in mids
            ]
            for model in models:
                model['pricing'] = dict(input_usd_per_1m=rng.randrange(1, 17) / 4,
                                        output_usd_per_1m=rng.randrange(1, 25) / 4)
                model['context_window_tokens'] = rng.choice((900, 1500, 4000))
            yield request, plan, models, candidates, predictions

    @staticmethod
    def policies():
        return [
            CostPolicy(allow_unknown_quality=True),
            CostPolicy(allow_unknown_quality=True, max_retries=2,
                       planner=ExtraCall('demo-model-a', 100, 40),
                       merge=ExtraCall('demo-model-b', 120, 30)),
            CostPolicy(allow_unknown_quality=True, input_includes_context=False,
                       max_retries=1, planner=ExtraCall('demo-model-b', 50, 20),
                       merge=ExtraCall('demo-model-a', 110, 40)),
        ]

    @staticmethod
    def solve(case, policy):
        request, plan, models, candidates, predictions = case
        allocations = assign_models(plan, candidates, predictions,
                                    request['constraints'], models,
                                    request=request, policy=policy)
        return choose_execution_plan(request, allocations)

    @staticmethod
    def normalized(decision):
        """Ignore presentation order/reasons; retain all decision costs."""
        return (
            decision['status'], decision.get('selected_plan'),
            sorted((row['subtask_id'], row['model_id'], row['estimated_task_cost_usd'])
                   for row in decision['assignments']),
            decision.get('overhead_cost_est_usd'),
            decision.get('estimated_total_cost_usd'),
            sorted((row['plan_type'], row['estimated_total_cost_usd'])
                   for row in decision['plan_comparison']),
        )

    def test_permuting_all_upstream_collection_orders_keeps_decision(self):
        rng = random.Random(421)
        for index, case in enumerate(self.cases()):
            for policy_index, policy in enumerate(self.policies()):
                expected = self.normalized(self.solve(case, policy))
                for permutation in range(5):
                    with self.subTest(case=index, policy=policy_index, permutation=permutation):
                        changed = deepcopy(case)
                        _, plan, models, candidates, predictions = changed
                        rng.shuffle(plan['subtasks'])
                        rng.shuffle(models)
                        rng.shuffle(predictions['predictions'])
                        pairs = list(candidates['eligible_models'].items())
                        rng.shuffle(pairs)
                        candidates['eligible_models'] = dict(pairs)
                        for mids in candidates['eligible_models'].values():
                            rng.shuffle(mids)
                        self.assertEqual(self.normalized(self.solve(changed, policy)), expected)

    def test_coupled_equal_cost_tie_is_stable_when_task_order_reverses(self):
        case = next(self.cases())
        request, plan, models, candidates, predictions = case
        plan['subtasks'][1]['depends_on'] = ['T1']
        plan['subtasks'][1]['input_refs'] = ['original_prompt', 'T1.output']
        for model in models:
            model['context_window_tokens'] = 20000
            model['pricing'] = dict(input_usd_per_1m=2 if model['model_id'].endswith('-a') else 1,
                                    output_usd_per_1m=0)
        for row in predictions['predictions']:
            values = {
                ('T1', 'demo-model-a'): (0, 900),
                ('T1', 'demo-model-b'): (1000, 100),
                ('T2', 'demo-model-a'): (0, 0),
                ('T2', 'demo-model-b'): (300, 0),
            }.get((row['subtask_id'], row['model_id']), (10000, 0))
            row['input_tokens_est'], row['output_tokens_est'] = values
        policy = CostPolicy(allow_unknown_quality=True, input_includes_context=False)
        first = self.solve(case, policy)
        self.assertEqual(first['selected_plan'], 'split')
        self.assertAlmostEqual(first['estimated_total_cost_usd'], .0012)
        self.assertEqual({row['subtask_id']: row['model_id'] for row in first['assignments']},
                         {'T1': 'demo-model-a', 'T2': 'demo-model-b'})
        plan['subtasks'].reverse()
        self.assertEqual(self.normalized(self.solve(case, policy)), self.normalized(first))

    def test_increasing_budget_preserves_feasibility_and_never_increases_cost(self):
        for index, case in enumerate(self.cases()):
            for policy_index, policy in enumerate(self.policies()):
                previous = None
                for budget in (0, .0001, .0005, .001, .002, .005, .01, .05, 1):
                    with self.subTest(case=index, policy=policy_index, budget=budget):
                        changed = deepcopy(case)
                        changed[0]['constraints']['budget_usd'] = budget
                        decision = self.solve(changed, policy)
                        if previous is not None and previous['status'] == 'feasible':
                            self.assertEqual(decision['status'], 'feasible')
                            self.assertLessEqual(decision['estimated_total_cost_usd'],
                                                 previous['estimated_total_cost_usd'])
                        previous = decision

    def test_removing_candidates_cannot_improve_the_minimum_cost(self):
        for index, case in enumerate(self.cases()):
            for policy_index, policy in enumerate(self.policies()):
                original = self.solve(case, policy)
                for sid, mids in case[3]['eligible_models'].items():
                    for removed in mids:
                        with self.subTest(case=index, policy=policy_index, task=sid, model=removed):
                            changed = deepcopy(case)
                            changed[3]['eligible_models'][sid].remove(removed)
                            changed[4]['predictions'] = [
                                row for row in changed[4]['predictions']
                                if (row['subtask_id'], row['model_id']) != (sid, removed)
                            ]
                            decision = self.solve(changed, policy)
                            if original['status'] == 'infeasible':
                                self.assertEqual(decision['status'], 'infeasible')
                            elif decision['status'] == 'feasible':
                                self.assertGreaterEqual(decision['estimated_total_cost_usd'],
                                                        original['estimated_total_cost_usd'])

    def test_scaling_all_prices_and_budget_preserves_allocation(self):
        for index, case in enumerate(self.cases()):
            for policy_index, policy in enumerate(self.policies()):
                for budget in (.001, .005, 1):
                    original_case = deepcopy(case)
                    original_case[0]['constraints']['budget_usd'] = budget
                    original = self.solve(original_case, policy)
                    for factor in (Decimal('0.1'), Decimal('3'), Decimal('10')):
                        with self.subTest(case=index, policy=policy_index, budget=budget, factor=factor):
                            changed = deepcopy(original_case)
                            changed[0]['constraints']['budget_usd'] = float(Decimal(str(budget)) * factor)
                            for model in changed[2]:
                                for key, price in model['pricing'].items():
                                    model['pricing'][key] = float(Decimal(str(price)) * factor)
                            decision = self.solve(changed, policy)
                            self.assertEqual(decision['status'], original['status'])
                            if original['status'] == 'feasible':
                                self.assertEqual(decision['selected_plan'], original['selected_plan'])
                                assignments = lambda d: sorted((r['subtask_id'], r['model_id'])
                                                               for r in d['assignments'])
                                self.assertEqual(assignments(decision), assignments(original))
                                self.assertAlmostEqual(decision['estimated_total_cost_usd'],
                                                       original['estimated_total_cost_usd'] * float(factor),
                                                       places=12)
                                self.assertAlmostEqual(decision['overhead_cost_est_usd'],
                                                       original['overhead_cost_est_usd'] * float(factor),
                                                       places=12)

    def test_solver_preserves_input_documents_and_policy(self):
        for index, case in enumerate(self.cases()):
            for policy_index, policy in enumerate(self.policies()):
                with self.subTest(case=index, policy=policy_index):
                    before = deepcopy((case, policy))
                    self.solve(case, policy)
                    self.assertEqual((case, policy), before)


if __name__ == '__main__':
    unittest.main()
