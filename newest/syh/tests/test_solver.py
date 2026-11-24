from copy import deepcopy
from decimal import Decimal
from itertools import product
import random
import unittest
from syh.src.contracts import ContractError
from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan


class SolverTests(unittest.TestCase):
    def setUp(self):
        self.r, self.p, self.m, self.c, self.pred = [load(s) for s in ('01_', '02_', '03_', '04_', '05_')]
        self.policy = CostPolicy(allow_unknown_quality=True)

    def solve(self):
        return choose_execution_plan(self.r, assign_models(self.p, self.c, self.pred, self.r['constraints'], self.m, request=self.r, policy=self.policy))

    def test_original_full_matrix_cost_hand_checked(self):
        d = self.solve()
        self.assertEqual(d['selected_plan'], 'split')
        self.assertAlmostEqual(d['estimated_total_cost_usd'], .000535 + .0013975)
        self.assertAlmostEqual(d['plan_comparison'][0]['estimated_total_cost_usd'], .0041)

    def test_planner_merge_transfer_retry_exactly_once(self):
        self.policy.input_includes_context = False
        self.policy.max_retries = 1
        self.policy.planner = ExtraCall('demo-model-a', 100, 50)
        self.policy.merge = ExtraCall('demo-model-a', 200, 100)
        d = self.solve()
        # split base .0019325, transfer 240*.5/1m=.00012,
        # planner .00015, merge .0003; reserve repeat split+transfer+merge
        split = d['plan_comparison'][1]['estimated_total_cost_usd']
        self.assertAlmostEqual(split, (.0019325 + .00012 + .0003)*2 + .00015)

    def test_overhead_can_make_direct_win(self):
        self.policy.merge = ExtraCall('demo-model-b', 500, 900)
        self.assertEqual(self.solve()['selected_plan'], 'direct')

    def test_direct_only(self):
        self.r['constraints']['allow_split'] = False
        self.assertEqual(self.solve()['selected_plan'], 'direct')

    def test_simple_plan_no_split(self):
        self.p['subtasks'] = []
        self.c['eligible_models'] = {'DIRECT': ['demo-model-b']}
        self.pred['predictions'] = self.pred['predictions'][:1]
        self.assertEqual(self.solve()['selected_plan'], 'direct')

    def test_budget_boundary(self):
        self.r['constraints']['budget_usd'] = .0019325
        self.assertEqual(self.solve()['status'], 'feasible')
        self.r['constraints']['budget_usd'] = .00193249
        self.assertEqual(self.solve()['status'], 'infeasible')

    def test_quality_unknown_closed_by_default(self):
        self.policy.allow_unknown_quality = False
        self.assertEqual(self.solve()['status'], 'infeasible')

    def test_quality_known_threshold(self):
        self.policy.allow_unknown_quality = False
        for m in self.m:
            m['quality_source'] = 'synthetic-test-scale-0-1'
            m['quality_scores'] = {d: .8 for d in self.p['direct_task']['dimensions']}
        self.policy.minimum_quality = {d: .7 for d in self.p['direct_task']['dimensions']}
        self.assertEqual(self.solve()['status'], 'feasible')
        self.policy.minimum_quality['math'] = .9
        self.assertEqual(self.solve()['status'], 'infeasible')

    def test_unavailable_context_modality_and_tools(self):
        for mutate in (lambda m: m.update(callable=False), lambda m: m.update(context_window_tokens=10),
                       lambda m: m.update(input_modalities=['image'])):
            self.m = load('03_')
            for m in self.m:
                mutate(m)
            self.assertEqual(self.solve()['status'], 'infeasible')

    def test_invalid_contracts(self):
        originals = deepcopy((self.r, self.p, self.c, self.pred))
        for mutate in (lambda: self.pred['predictions'].pop(),
                       lambda: self.pred['predictions'].append(self.pred['predictions'][0]),
                       lambda: self.pred['predictions'][0].update(output_tokens_est=True),
                       lambda: self.p.update(request_id='other'),
                       lambda: self.p['subtasks'][0].update(depends_on=['T2']),
                       lambda: self.p['subtasks'][0].update(input_refs=['T2.output']),
                       lambda: self.r['constraints'].update(budget_usd=float('nan'))):
            self.r, self.p, self.c, self.pred = deepcopy(originals)
            mutate()
            with self.assertRaises(ContractError):
                self.solve()

    def test_randomized_independent_exhaustive_oracle(self):
        rng = random.Random(20261023)
        for _ in range(60):
            for row in self.pred['predictions']:
                row['input_tokens_est'] = rng.randrange(20, 500)
                row['output_tokens_est'] = rng.randrange(20, 800)
            for m in self.m:
                m['pricing']['input_usd_per_1m'] = rng.randrange(1, 20) / 10
                m['pricing']['output_usd_per_1m'] = rng.randrange(1, 50) / 10
            self.policy.max_retries = rng.randrange(3)
            self.policy.merge = ExtraCall('demo-model-b', 70, 30)
            preds = {(x['subtask_id'], x['model_id']): x for x in self.pred['predictions']}
            prices = {m['model_id']: m['pricing'] for m in self.m}
            def raw(sid, mid):
                row, pr = preds[sid, mid], prices[mid]
                return (Decimal(row['input_tokens_est'])*Decimal(str(pr['input_usd_per_1m'])) + Decimal(row['output_tokens_est'])*Decimal(str(pr['output_usd_per_1m']))) / Decimal(1000000)
            direct = raw('DIRECT', 'demo-model-b') * (1+self.policy.max_retries)
            merge = (Decimal(70)*Decimal(str(prices['demo-model-b']['input_usd_per_1m'])) + Decimal(30)*Decimal(str(prices['demo-model-b']['output_usd_per_1m']))) / Decimal(1000000)
            split = min((raw('T1', a)+raw('T2', b)+merge)*(1+self.policy.max_retries) for a,b in product(prices, repeat=2))
            d = self.solve()
            self.assertAlmostEqual(d['estimated_total_cost_usd'], float(min(direct, split)))


if __name__ == '__main__':
    unittest.main()
