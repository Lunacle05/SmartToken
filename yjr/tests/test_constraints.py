"""Independent hand-calculated budget/window boundaries on SYH's existing solver."""
import unittest
from syh.src.mocks import load
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.plan_selector import choose_execution_plan
from yjr.src.optimizer.constraints import is_feasible


class ConstraintBoundaries(unittest.TestCase):
    def test_budget_and_window_equalities(self):
        # DIRECT model-b: (500*1 + 900*4)/1e6 = .0041 USD;
        # generation cap 1024 reserves 500+1024=1524 context tokens.
        for budget, window, feasible in [(0.0041, 1524, True), (0.004099, 1524, False), (0.0041, 1523, False)]:
            request, plan, candidates, predictions, models = load('01_'), load('02_'), load('04_'), load('05_'), load('03_')
            request['constraints'].update(budget_usd=budget, allow_split=False)
            plan['subtasks'] = []
            candidates['eligible_models'] = {'DIRECT': ['demo-model-b']}
            predictions['predictions'] = [p for p in predictions['predictions'] if p['subtask_id'] == 'DIRECT']
            models[1]['context_window_tokens'] = window
            allocations = assign_models(plan, candidates, predictions, request['constraints'], models,
                                        request=request, policy=CostPolicy(allow_unknown_quality=True), is_feasible=is_feasible)
            decision = choose_execution_plan(request, allocations)
            with self.subTest(budget=budget, window=window):
                self.assertEqual(decision['status'] == 'feasible', feasible)
                if feasible:
                    self.assertAlmostEqual(decision['estimated_total_cost_usd'], 0.0041)
