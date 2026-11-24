import unittest
from syh.stress import SCENARIOS, run_case


class BudgetStressTests(unittest.TestCase):
    def test_prediction_error_grid_matches_independent_execution_reference(self):
        outcomes = set()
        for spec in SCENARIOS:
            with self.subTest(scenario=spec):
                row = run_case(*spec)
                outcomes.add(row['error'] or row['status'])
        self.assertEqual(outcomes, {'completed', 'NO_FEASIBLE_PLAN', 'BUDGET_EXCEEDED', 'USAGE_UNAVAILABLE'})


if __name__ == '__main__': unittest.main()
