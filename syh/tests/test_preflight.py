from copy import deepcopy
import unittest
from syh.src.contracts import ContractError, number, validate_models
from syh.src.mocks import load, mock_service
from syh.src.optimizer.costs import CostPolicy, ExtraCall
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.plan_selector import choose_execution_plan


class PreflightTests(unittest.TestCase):
    def planner_service(self):
        service = mock_service()
        service.policy.planner = ExtraCall('demo-model-a', 110, 250)
        service.planner_receipts = lambda r: [dict(load('07_'), subtask_id='PLANNER')]
        return service

    def test_zero_budget_stops_before_paid_analyze(self):
        service = self.planner_service()
        entered = []
        service.analyze = lambda r: entered.append(r)
        request = load('01_'); request['constraints']['budget_usd'] = 0
        result = service.run(request)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertEqual(entered, [])
        self.assertEqual(service.adapter.calls, [])
        self.assertEqual(result['actual_total_cost_usd'], 0)
        self.assertNotIn('overhead_trace', result)
        self.assertFalse(any(e['kind'] == 'call_started' for e in service.run_store.inspect(request['request_id'])['events']))

    def test_planner_catalog_and_policy_rejected_before_analyze(self):
        mutations = [lambda s: s.models[0]['pricing'].update(input_usd_per_1m='bad-price'),
                     lambda s: s.models[0].update(callable=False),
                     lambda s: s.models[0].update(context_window_tokens=1),
                     lambda s: s.models[0].update(input_modalities=['image']),
                     lambda s: setattr(s.policy, 'planner', ExtraCall('missing', 1, 1)),
                     lambda s: s.policy.minimum_quality.update(math=float('nan'))]
        for mutate in mutations:
            with self.subTest(mutate=mutate):
                service = self.planner_service(); entered = []
                service.analyze = lambda r: entered.append(r)
                mutate(service)
                result = service.run(load('01_'))
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(result['actual_total_cost_usd'], 0)
                self.assertEqual(entered, [])
                self.assertEqual(service.adapter.calls, [])

    def test_planner_started_is_journaled_before_analyze(self):
        service = self.planner_service(); original = service.analyze
        def analyze(request):
            event = service.run_store.inspect(request['request_id'])['events'][-1]
            self.assertEqual((event['kind'], event['subtask_id']), ('call_started', 'PLANNER'))
            return original(request)
        service.analyze = analyze
        result = service.run(load('01_'))
        self.assertEqual(result['status'], 'completed')
        self.assertAlmostEqual(result['actual_total_cost_usd'], .001665)

    def test_malformed_planner_container_preserves_unknown_cost(self):
        service = self.planner_service()
        service.planner_receipts = lambda r: 42
        result = service.run(load('01_'))
        self.assertIsNone(result['actual_total_cost_usd'])
        self.assertEqual(len(result['overhead_trace']), 1)
        self.assertEqual(service.adapter.calls, [])

    def test_duplicate_planner_receipts_are_not_double_billed(self):
        service = self.planner_service()
        receipt = dict(load('07_'), subtask_id='PLANNER')
        service.planner_receipts = lambda r: [receipt, deepcopy(receipt)]
        result = service.run(load('01_'))
        self.assertIsNone(result['actual_total_cost_usd'])
        self.assertEqual(len(result['overhead_trace']), 1)
        self.assertEqual(service.adapter.calls, [])

    def test_huge_latency_or_unrepresentable_billing_does_not_erase_call(self):
        for field in ('latency_ms', 'input_tokens'):
            with self.subTest(field=field):
                service = mock_service()
                receipt = load('07_'); receipt[field] = 10 ** 400
                service.adapter.responses = [receipt]
                result = service.run(load('01_'))
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(len(service.adapter.calls), 1)
                self.assertEqual(len(result['execution_trace']), 1)
                self.assertIsNone(result['actual_total_cost_usd'])

    def test_upstream_callbacks_cannot_modify_budget_or_original_request(self):
        service = mock_service(); original = service.analyze
        request = load('01_'); saved = deepcopy(request)
        def analyze(r):
            r['constraints']['budget_usd'] = 0
            return original(r)
        service.analyze = analyze
        self.assertEqual(service.run(request)['status'], 'completed')
        self.assertEqual(request, saved)

    def solve(self, models=None, policy=None, callback=None):
        r, p, m, c, pred = [load(s) for s in ('01_', '02_', '03_', '04_', '05_')]
        kwargs = dict(request=r, policy=policy or CostPolicy(allow_unknown_quality=True))
        if callback is not None: kwargs['is_feasible'] = callback
        return choose_execution_plan(r, assign_models(p, c, pred, r['constraints'], m if models is None else models, **kwargs))

    def test_quality_callback_cannot_bypass_runtime_capabilities(self):
        for updates in ({'callable':False}, {'input_modalities':['image']}, {'context_window_tokens':10}):
            models = load('03_')
            for model in models: model.update(updates)
            self.assertEqual(self.solve(models=models, callback=lambda *args: (True, 'approved'))['status'], 'infeasible')

    def test_quality_callback_cannot_mutate_price_snapshot(self):
        def callback(task, model, constraints):
            model['pricing']['input_usd_per_1m'] = 0
            model['pricing']['output_usd_per_1m'] = 0
            constraints['budget_usd'] = 0
            return True, 'approved'
        self.assertAlmostEqual(self.solve(callback=callback)['estimated_total_cost_usd'], .0019325)

    def test_invalid_policy_and_callback_types_rejected(self):
        for policy in (CostPolicy(minimum_quality={'math':float('nan')}),
                       CostPolicy(input_includes_context='false'), CostPolicy(max_retries=True),
                       CostPolicy(minimum_quality={'invented_dimension':.5})):
            with self.assertRaises(ContractError): self.solve(policy=policy)
        with self.assertRaises(ContractError): self.solve(callback=lambda *args: ('false', 'bad'))

    def test_unusable_merge_only_eliminates_split(self):
        # Planner is common to both plans; merge is only a Split prerequisite.
        policy = CostPolicy(allow_unknown_quality=True, merge=ExtraCall('demo-model-a', 10000, 1))
        self.assertEqual(self.solve(policy=policy)['selected_plan'], 'direct')
        policy.planner, policy.merge = policy.merge, None
        self.assertEqual(self.solve(policy=policy)['status'], 'infeasible')

    def test_catalog_shapes_and_huge_numbers_fail_cleanly(self):
        self.assertFalse(number(10 ** 400))
        for update in ({'supports_tools':'false'}, {'input_modalities':'text'}, {'provider':None}, {'quality_source':[]}, {'model_id':[]}):
            models = load('03_'); models[0].update(update)
            with self.assertRaises(ContractError): validate_models(models)


if __name__ == '__main__':
    unittest.main()
