from decimal import Decimal
import unittest
from syh.benchmark import synthetic_case, exhaustive_reference
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan


class AdversarialSolverTests(unittest.TestCase):
    def test_positive_transfer_ties_use_a_tight_remaining_cost_bound(self):
        request, plan, models, candidates, predictions, policy = synthetic_case(8, False)
        for model in models:
            model['pricing'] = dict(input_usd_per_1m=1, output_usd_per_1m=1)
            model['context_window_tokens'] = 10000
        for row in predictions['predictions']:
            row['input_tokens_est'] = 1000 if row['subtask_id']=='DIRECT' else 20
            row['output_tokens_est'] = 1000 if row['subtask_id']=='DIRECT' else 10
        stats = {}
        allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                    request=request, policy=policy, diagnostics=stats)
        reference = exhaustive_reference(request, plan, models, candidates, predictions, policy)
        for row in allocations:
            self.assertEqual(row['best']['total'], reference[row['plan_type']]['best']['total'])
            self.assertEqual(row['best']['assignment'], reference[row['plan_type']]['best']['assignment'])
        # Base 120 + five transferred outputs (50) + merge 170,
        # all repeated once; planner 130 is charged once: 810 micro-USD.
        self.assertEqual(allocations[1]['best']['total'], Decimal('.000810'))
        self.assertLessEqual(stats['split']['visited_nodes'], 33)
        self.assertEqual(stats['split']['complete_allocations'], 1)
        self.assertEqual(choose_execution_plan(request, allocations)['selected_plan'], 'split')
        request['constraints']['budget_usd'] = .000809
        rejected = choose_execution_plan(request, assign_models(plan, candidates, predictions,
            request['constraints'], models, request=request, policy=policy))
        self.assertEqual(rejected['status'], 'infeasible')


if __name__ == '__main__': unittest.main()
