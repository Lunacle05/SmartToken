from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from syh.src.mocks import load, mock_service, MockAdapter
from syh.src.optimizer.costs import ExtraCall


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.s, self.r = mock_service(), load('01_')

    def test_dag_context_and_actual_recompute(self):
        result = self.s.run(self.r)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual([c['subtask_id'] for c in self.s.adapter.calls], ['T1','T2'])
        self.assertIn('20%', self.s.adapter.calls[1]['messages'][0]['content'])
        self.assertAlmostEqual(result['actual_total_cost_usd'], .000555*2)
        self.assertIsNone(result['quality_check_passed'])

    def test_reverse_order_still_topological(self):
        p = load('02_'); p['subtasks'].reverse()
        self.s.analyze = lambda r: p
        self.assertEqual(self.s.run(self.r)['status'], 'completed')
        self.assertEqual([c['subtask_id'] for c in self.s.adapter.calls], ['T1','T2'])

    def test_direct(self):
        self.r['constraints']['allow_split'] = False
        result = self.s.run(self.r)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['execution_trace'][0]['subtask_id'], 'DIRECT')

    def test_infeasible_never_calls(self):
        self.r['constraints']['budget_usd'] = 0
        result = self.s.run(self.r)
        self.assertEqual(result['error']['code'], 'NO_FEASIBLE_PLAN')
        self.assertEqual(self.s.adapter.calls, [])

    def test_unknown_usage_retained_no_retry(self):
        self.s.adapter = MockAdapter([load('08_')])
        self.s.policy.max_retries = 2
        result = self.s.run(self.r)
        self.assertEqual(result['error']['code'], 'USAGE_UNAVAILABLE')
        self.assertIsNone(result['actual_total_cost_usd'])
        self.assertIsNone(result['execution_trace'][0]['actual_cost_usd'])
        self.assertEqual(len(self.s.adapter.calls), 1)

    def test_estimated_usage_is_not_actual(self):
        response = load('07_'); response['usage_source'] = 'estimated'
        self.s.adapter = MockAdapter([response])
        result = self.s.run(self.r)
        self.assertIsNone(result['actual_total_cost_usd'])
        self.assertEqual(result['execution_trace'][0]['reported_input_tokens'], 110)

    def test_known_billed_failure_retry_accounted(self):
        response = load('07_')
        response.update(status='failed', text=None, error=dict(code='MODEL_API_ERROR', message='billed failure'))
        self.s.adapter = MockAdapter([response])
        self.s.policy.max_retries = 1
        result = self.s.run(self.r)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(len(result['execution_trace']), 3)
        self.assertAlmostEqual(result['actual_total_cost_usd'], .000555*3)

    def test_retry_exhausted_preserves_billed_failure(self):
        response = load('07_'); response.update(status='failed', text=None, error=dict(code='MODEL_API_ERROR', message='billed'))
        self.s.adapter = MockAdapter([response])
        result = self.s.run(self.r)
        self.assertEqual(result['status'], 'failed')
        self.assertAlmostEqual(result['actual_total_cost_usd'], .000555)
        self.assertIsNone(result['final_answer'])

    def test_runtime_budget_reserves_generation_cap(self):
        self.r['constraints']['budget_usd'] = .002
        result = self.s.run(self.r)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertEqual(len(self.s.adapter.calls), 0)

    def test_actual_overshoot_preserved_and_stops(self):
        response = load('07_'); response['output_tokens'] = 100000
        self.s.adapter = MockAdapter([response])
        result = self.s.run(self.r)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertGreater(result['actual_total_cost_usd'], .05)
        self.assertEqual(len(self.s.adapter.calls), 1)

    def test_context_recount_stops(self):
        self.s.count_input_tokens = lambda m, messages: 9000
        result = self.s.run(self.r)
        self.assertEqual(result['error']['code'], 'CONTEXT_TOO_SMALL')
        self.assertEqual(len(self.s.adapter.calls), 0)

    def test_adapter_exception_and_malformed_response_preserve_attempt(self):
        for fn in (lambda **kw: {'bad': 'response'}, lambda **kw: None,
                   lambda **kw: [], lambda **kw: (_ for _ in ()).throw(TimeoutError())):
            self.s = mock_service(); self.s.adapter.call_llm = fn
            result = self.s.run(self.r)
            self.assertEqual(result['status'], 'failed')
            self.assertIsNone(result['actual_total_cost_usd'])
            self.assertEqual(len(result['execution_trace']), 1)

    def test_merge_and_planner_actuals_not_double_counted(self):
        self.s.policy.planner = ExtraCall('demo-model-a', 110, 250)
        self.s.policy.merge = ExtraCall('demo-model-a', 110, 250)
        self.s.planner_receipts = lambda r: [dict(load('07_'), subtask_id='PLANNER')]
        result = self.s.run(self.r)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(len(result['execution_trace']), 2)
        self.assertEqual(len(result['overhead_trace']), 2)
        self.assertAlmostEqual(result['actual_overhead_cost_usd'], .000555*2)
        self.assertAlmostEqual(result['actual_total_cost_usd'], .000555*4)

    def test_jsonl_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.s.log_path = Path(tmp) / 'run.jsonl'
            result = self.s.run(self.r)
            rows = [json.loads(line) for line in self.s.log_path.read_text(encoding='utf-8').splitlines()]
            self.assertEqual([r['kind'] for r in rows if r['kind'] not in ('execution_metadata', 'prediction_metadata')], ['catalog_snapshot','decision','call_started','execution','call_started','execution','result'])
            self.assertEqual(next(r for r in rows if r['kind'] == 'result')['actual_total_cost_usd'], result['actual_total_cost_usd'])

    def test_three_and_four_steps(self):
        for n in (3, 4):
            self.s = mock_service()
            p, c, pred = load('02_'), load('04_'), load('05_')
            for i in range(3, n+1):
                task = deepcopy(p['subtasks'][1])
                task.update(subtask_id=f'T{i}', depends_on=[f'T{i-1}'], input_refs=[f'T{i-1}.output'])
                p['subtasks'].append(task)
                c['eligible_models'][f'T{i}'] = ['demo-model-a']
                pred['predictions'].append(dict(subtask_id=f'T{i}', model_id='demo-model-a', input_tokens_est=100, output_tokens_est=100))
            self.s.analyze = lambda r: deepcopy(p)
            self.s.filter_candidates = lambda p: deepcopy(c)
            self.s.predict_tokens = lambda p,c,g: deepcopy(pred)
            result = self.s.run(self.r)
            self.assertEqual(result['status'], 'completed')
            self.assertEqual(len(result['execution_trace']), n)

    def test_upstream_failure_is_structured(self):
        self.s.predict_tokens = lambda *a: (_ for _ in ()).throw(RuntimeError('test'))
        result = self.s.run(self.r)
        self.assertEqual(result['error']['code'], 'PREDICTOR_ERROR')
        self.assertEqual(self.s.adapter.calls, [])

    def test_message_builder_failure_preserves_prior_billing(self):
        original = self.s.build_messages
        def build(task, context):
            if task['subtask_id'] == 'T2':
                raise RuntimeError('builder test failure')
            return original(task, context)
        self.s.build_messages = build
        result = self.s.run(self.r)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(len(result['execution_trace']), 1)
        self.assertAlmostEqual(result['actual_total_cost_usd'], .000555)

    def test_planner_sunk_cost_preserved_when_infeasible(self):
        self.s.policy.planner = ExtraCall('demo-model-a', 110, 250)
        self.s.planner_receipts = lambda r: [dict(load('07_'), subtask_id='PLANNER')]
        self.r['constraints']['budget_usd'] = .001
        result = self.s.run(self.r)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(self.s.adapter.calls, [])
        self.assertAlmostEqual(result['actual_total_cost_usd'], .000555)
        self.assertAlmostEqual(result['actual_overhead_cost_usd'], .000555)


if __name__ == '__main__':
    unittest.main()
