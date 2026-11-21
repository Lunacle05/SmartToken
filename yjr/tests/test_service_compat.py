"""Read-only reuse of SYH service, solver and doubles; zero network calls."""
import unittest
from syh.src.mocks import load, MockAdapter, mock_messages, mock_counter
from syh.src.service import RunService
from syh.src.optimizer.costs import CostPolicy
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.optimizer.constraints import is_feasible


class ServiceTests(unittest.TestCase):
    def run_case(self, *, unknown=True, direct=False, budget=0.05, window=8192):
        models, plan, request = load('03_'), load('02_'), load('01_')
        request['constraints']['budget_usd'] = budget
        if direct:
            plan['subtasks'] = []
        for m in models:
            m['context_window_tokens'] = window
        catalog = Catalog(models, allow_unknown_quality=unknown)
        def predictions(p, candidates, generation):
            # Explicit synthetic matrix for compatibility, NOT a Token predictor.
            return dict(schema_version='1.0', request_id=p['request_id'], predictor_version='synthetic-compat',
                        predictions=[dict(subtask_id=s, model_id=m, input_tokens_est=500, output_tokens_est=900)
                                     for s, mids in candidates['eligible_models'].items() for m in mids])
        adapter = MockAdapter()
        service = RunService(analyze=lambda r: plan, filter_candidates=catalog.filter_candidates,
                             predict_tokens=predictions, models=models, adapter=adapter,
                             build_messages=mock_messages, count_input_tokens=mock_counter,
                             policy=CostPolicy(allow_unknown_quality=unknown), is_feasible=is_feasible)
        result = service.run(request)
        return result, adapter

    def test_mock_end_to_end(self):
        result, adapter = self.run_case()
        self.assertEqual(result['status'], 'completed')
        self.assertTrue(adapter.calls)

    def test_direct_only(self):
        result, adapter = self.run_case(direct=True)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['selected_plan'], 'direct')
        self.assertEqual(len(adapter.calls), 1)

    def test_no_candidates_budget_and_predicted_context(self):
        for kwargs in (dict(unknown=False), dict(budget=0), dict(window=1024)):
            result, adapter = self.run_case(**kwargs)
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(adapter.calls, [])
