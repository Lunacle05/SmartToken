from copy import deepcopy
import unittest
from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.r, self.p, self.m, self.c, self.pred = [load(s) for s in ('01_', '02_', '03_', '04_', '05_')]
        self.policy = CostPolicy(allow_unknown_quality=True)

    def solve(self, diagnostics=None):
        return assign_models(self.p, self.c, self.pred, self.r['constraints'], self.m,
                             request=self.r, policy=self.policy, diagnostics=diagnostics)

    def test_separable_path_evaluates_one_complete_assignment(self):
        stats = {}
        result = choose_execution_plan(self.r, self.solve(stats))
        self.assertEqual(stats['split']['algorithm'], 'separable_exact')
        self.assertEqual(stats['split']['cartesian_combinations'], 4)
        self.assertEqual(stats['split']['complete_allocations'], 1)
        self.assertAlmostEqual(result['estimated_total_cost_usd'], .0019325)
        self.assertNotIn('diagnostics', result)
        for row in result['assignments']:
            self.assertIn(row['subtask_id']+'/'+row['model_id'], row['selection_reason'])
            self.assertIn('cost difference vs direct:', row['selection_reason'])

    def test_transfer_requires_global_choice_not_local_cheapest(self):
        a, b = [m['model_id'] for m in self.m]
        self.m[0]['pricing'] = dict(input_usd_per_1m=1, output_usd_per_1m=0)
        self.m[1]['pricing'] = dict(input_usd_per_1m=0, output_usd_per_1m=1)
        self.m[0]['context_window_tokens'] = 20
        self.m[1]['context_window_tokens'] = 200
        self.r['generation']['max_output_tokens'] = 1
        self.policy.input_includes_context = False
        values = {('DIRECT', b):(0, 100), ('T1', a):(0, 20), ('T1', b):(0, 10),
                  ('T2', a):(6, 1), ('T2', b):(0, 30)}
        for row in self.pred['predictions']:
            row['input_tokens_est'], row['output_tokens_est'] = values[row['subtask_id'], row['model_id']]
        stats = {}; result = choose_execution_plan(self.r, self.solve(stats))
        self.assertEqual({x['subtask_id']:x['model_id'] for x in result['assignments']}, {'T1':b, 'T2':a})
        self.assertAlmostEqual(result['estimated_total_cost_usd'], .000026)
        self.assertGreater(stats['split']['pruned_context'], 0)

    def test_equal_cost_large_pool_prunes_without_losing_canonical_tie(self):
        template = self.m[0]
        self.m = []
        for i in range(20):
            model = deepcopy(template)
            model['model_id'] = f'model-{i:02d}'
            model['pricing'] = dict(input_usd_per_1m=0, output_usd_per_1m=0)
            self.m.append(model)
        task = self.p['subtasks'][0]
        self.p['subtasks'] = []
        for i in range(4):
            t = deepcopy(task); t['subtask_id'] = f'T{i+1}'
            t['depends_on'] = [f'T{i}'] if i else []
            t['input_refs'] = ['original_prompt'] + [f'{sid}.output' for sid in t['depends_on']]
            self.p['subtasks'].append(t)
        self.c['eligible_models'] = {sid:[m['model_id'] for m in reversed(self.m)] for sid in ['DIRECT', 'T1', 'T2', 'T3', 'T4']}
        self.pred['predictions'] = [dict(subtask_id=sid, model_id=mid, input_tokens_est=10, output_tokens_est=10)
                                    for sid, mids in self.c['eligible_models'].items() for mid in mids]
        self.r['constraints'].update(max_subtasks=4, budget_usd=0)
        self.policy.input_includes_context = False
        stats = {}; allocations = self.solve(stats)
        self.assertEqual(allocations[1]['best']['assignment'], {f'T{i+1}':'model-00' for i in range(4)})
        self.assertEqual(stats['split']['cartesian_combinations'], 160000)
        self.assertLess(stats['split']['visited_nodes'], 100)
        self.assertEqual(stats['split']['complete_allocations'], 1)
        decision = choose_execution_plan(self.r, allocations)
        self.assertEqual(decision['selected_plan'], 'direct')
        self.assertIn('Direct wins the tie', decision['assignments'][0]['selection_reason'])

    def test_root_budget_bound_keeps_budget_failure_reason(self):
        self.r['constraints']['budget_usd'] = 0
        self.policy.input_includes_context = False
        stats = {}; allocations = self.solve(stats)
        for row in allocations:
            self.assertIsNone(row['best'])
            self.assertIn('BUDGET_EXCEEDED', row['reasons'])
            self.assertEqual(stats[row['plan_type']]['complete_allocations'], 0)


if __name__ == '__main__':
    unittest.main()
