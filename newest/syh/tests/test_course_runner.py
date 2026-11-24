"""课程许可与真实 SYH Runner 回归；仅生成回执为合成数据，不加载权重或联网。"""
from copy import deepcopy
import json
from unittest import TestCase, main
from unittest.mock import Mock

from syh.src.contracts import ContractError, validate_request
from syh.src.course_execution import CourseExecution, create_course_service
from syh.src.mocks import MockAdapter, load, mock_service
from syh.src.optimizer.costs import ExtraCall, usd
from syh.src.service import RunService
from syh.src.workflow_runner.runner import execute_plan


def estimated(**changes):
    return dict(load('07_'), usage_source='estimated', **changes)


class EstimatedAdapter(MockAdapter):
    def __init__(self, receipts=None):
        super().__init__([estimated() for _ in range(16)] if receipts is None else receipts)


class CourseRunnerTests(TestCase):
    def setUp(self):
        self.service, self.request = mock_service(), load('01_')
        self.adapter = self.service.adapter = EstimatedAdapter()
        self.service.count_input_tokens = lambda mid, messages: 10

    def approve(self, **limits):
        return create_course_service(self.service, trusted_adapter=self.adapter, **limits)

    def events(self, kind):
        return [event for event in self.service.run_store.inspect(self.request['request_id'])['events']
                if event['kind'] == kind]

    def assert_no_actual(self, result):
        self.assertIsNone(result['actual_total_cost_usd'])
        for row in result['execution_trace'] + result.get('overhead_trace', []):
            for key in ('actual_input_tokens', 'actual_output_tokens', 'actual_cost_usd'):
                self.assertIsNone(row[key])
        self.assertEqual(result['actual_overhead_cost_usd'], None if result.get('overhead_trace') else 0)

    def standalone(self, **changes):
        args = dict(task_plan=load('02_'), models=self.service.models, adapter=self.adapter,
                    build_messages=self.service.build_messages, count_input_tokens=self.service.count_input_tokens,
                    policy=self.service.policy, course_execution=self.service.course_execution)
        args.update(changes)
        decision = dict(request_id=self.request['request_id'], status='feasible', selected_plan='split',
                        assignments=[dict(subtask_id=sid, model_id='demo-model-a', estimated_task_cost_usd=.001)
                                     for sid in ('T1', 'T2')])
        return execute_plan(self.request, decision, **args)

    def test_default_estimated_fails_closed_without_retry(self):
        self.service.policy.max_retries = 3
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'USAGE_UNAVAILABLE')
        self.assertEqual(len(self.adapter.calls), 1)
        self.assert_no_actual(result)
        self.assertEqual(self.events('course_usage'), [])

    def test_default_unknown_production_usage_still_stops(self):
        self.adapter.responses = [load('08_')]
        self.service.policy.max_retries = 3
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'USAGE_UNAVAILABLE')
        self.assertEqual(len(self.adapter.calls), 1)
        self.assert_no_actual(result)

    def test_default_permission_and_json_flags_cannot_enable_course(self):
        for permission in (CourseExecution(), {}, True, {'enabled': True, 'max_calls': 16}):
            with self.subTest(permission=type(permission).__name__):
                self.setUp()
                self.service.course_execution = permission
                self.service.analyze = Mock(side_effect=AssertionError('不应开始分析'))
                result = self.service.run(self.request)
                self.assertEqual(result['status'], 'failed')
                self.assertFalse(self.adapter.calls)
                self.service.analyze.assert_not_called()
                self.assert_no_actual(result)

    def test_http_json_body_cannot_enable_permission(self):
        # 复用 /run 的 JSON→校验→Service 边界，不启动网络服务或加载 Web 框架。
        self.request.update(course_execution={'enabled': True, 'max_total_tokens': 32768},
                            execution_mode='course_mock', usage_provenance='estimated')
        self.service.execution_mode = 'course_mock'
        payload = json.loads(json.dumps(self.request))
        validate_request(payload)
        result = self.service.run(payload)
        self.assertEqual(result['error']['code'], 'USAGE_UNAVAILABLE')
        self.assertIsNone(self.service.course_execution)
        self.assertEqual(len(self.adapter.calls), 1)
        self.assert_no_actual(result)

    def test_approved_completes_original_topology_and_audits_separate_ledger(self):
        self.approve()
        original = self.service.analyze
        self.service.analyze = lambda request: dict(original(request), subtasks=list(reversed(load('02_')['subtasks'])))
        result = self.service.run(self.request)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['selected_plan'], 'split')
        self.assertEqual([call['subtask_id'] for call in self.adapter.calls], ['T1', 'T2'])
        self.assertIn('20%', self.adapter.calls[1]['messages'][0]['content'])
        self.assert_no_actual(result)
        rows = self.events('course_usage')
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1]['simulated_cumulative_tokens'], 720)
        self.assertEqual(rows[-1]['permit_cumulative']['calls'], 2)
        self.assertAlmostEqual(rows[-1]['simulated_cumulative_cost_usd'], .00111)
        self.assertGreater(rows[1]['budget_guard']['simulated_spent_before_usd'], 0)
        self.assertTrue(all(row['accepted'] and row['budget_guard']['within_budget'] for row in rows))
        for row, receipt in zip(rows, result['execution_trace']):
            model = next(model for model in self.service.models if model['model_id'] == row['model_id'])
            self.assertEqual(row['simulated_cost_usd'], float(usd(110, 250, model)))
            self.assertEqual(receipt['reported_input_tokens'], 110)
            self.assertEqual(receipt['reported_output_tokens'], 250)
        metadata = self.events('execution_metadata')[0]
        self.assertEqual(metadata['mode'], 'course_mock')
        self.assertEqual(metadata['source']['usage_provenance'], 'estimated')
        self.assertEqual(self.service.run(self.request), result)
        self.assertEqual(len(self.adapter.calls), 2)

    def test_explicit_internal_constructor_parameter(self):
        self.approve()
        service = RunService(analyze=self.service.analyze, filter_candidates=self.service.filter_candidates,
                             predict_tokens=self.service.predict_tokens, models=self.service.models,
                             adapter=self.adapter, build_messages=self.service.build_messages,
                             count_input_tokens=self.service.count_input_tokens, policy=self.service.policy,
                             course_execution=self.service.course_execution)
        result = service.run(self.request)
        self.assertEqual(result['status'], 'completed')
        self.assert_no_actual(result)

    def test_direct_and_merge_use_same_runner_and_null_actuals(self):
        for merge in (False, True):
            with self.subTest(merge=merge):
                self.setUp()
                if merge:
                    self.service.policy.merge = ExtraCall('demo-model-a', 110, 250)
                else:
                    self.request['constraints']['allow_split'] = False
                self.approve()
                result = self.service.run(self.request)
                self.assertEqual(result['status'], 'completed')
                self.assertEqual([call['subtask_id'] for call in self.adapter.calls],
                                 ['T1', 'T2', 'MERGE'] if merge else ['DIRECT'])
                self.assert_no_actual(result)
                self.assertEqual(len(self.events('course_usage')), 3 if merge else 1)

    def test_wrong_adapter_identity_rejected_before_pipeline(self):
        self.approve()
        class EqualAdapter(EstimatedAdapter):
            def __eq__(self, other):
                return True
        other = self.service.adapter = EqualAdapter()
        self.service.analyze = Mock()
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'INVALID_REQUEST')
        self.service.analyze.assert_not_called()
        self.assertFalse(other.calls)
        self.assert_no_actual(result)

    def test_wrong_adapter_standalone_is_rejected(self):
        self.approve()
        other = EstimatedAdapter()
        result = self.standalone(adapter=other)
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(other.calls)
        self.assert_no_actual(result)

    def test_provider_receipt_is_rejected_not_actual_even_at_zero_price(self):
        for price in (0, .5):
            with self.subTest(price=price):
                self.setUp()
                for model in self.service.models:
                    model['pricing'] = dict(input_usd_per_1m=price, output_usd_per_1m=price)
                self.adapter.responses = [load('07_')]
                self.approve()
                result = self.service.run(self.request)
                self.assertEqual(result['error']['code'], 'USAGE_UNAVAILABLE')
                self.assertEqual(len(self.adapter.calls), 1)
                self.assert_no_actual(result)
                self.assertEqual(result['execution_trace'][0]['usage_source'], 'provider')
                row = self.events('course_usage')[0]
                self.assertFalse(row['accepted'])
                self.assertIsNone(row['simulated_cost_usd'])
                self.assertEqual(row['simulated_cumulative_cost_usd'], 0)

    def test_unknown_malformed_exception_and_wrong_identity_keep_attempt(self):
        bad_tokens = (True, -1, 1.5, '110', None, float('nan'))
        responses = [None, [], {'bad': 'shape'}, load('08_'),
                     dict(estimated(), request_id='wrong'),
                     dict(estimated(), usage_source='mock'),
                     dict(estimated(), status='invalid')]
        responses += [dict(estimated(), input_tokens=value) for value in bad_tokens]
        responses += [dict(estimated(), output_tokens=value) for value in bad_tokens]
        for response in responses + [TimeoutError()]:
            with self.subTest(response=response):
                self.setUp()
                def call(**kwargs):
                    self.adapter.calls.append(deepcopy(kwargs))
                    if isinstance(response, Exception):
                        raise response
                    return response
                self.adapter.call_llm = call
                self.approve()
                result = self.service.run(self.request)
                self.assertEqual(result['error']['code'], 'USAGE_UNAVAILABLE')
                self.assertEqual(len(self.adapter.calls), 1)
                self.assertEqual(len(result['execution_trace']), 1)
                self.assert_no_actual(result)
                self.assertFalse(self.events('course_usage')[0]['accepted'])
                self.assertTrue(self.events('course_usage')[0]['permit_cumulative']['stopped'])

    def test_unknown_receipt_stops_permission_across_requests(self):
        self.approve()
        self.adapter.responses = [load('08_')]
        self.service.run(self.request)
        self.request['request_id'] += '-new'
        result = self.service.run(self.request)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(len(self.adapter.calls), 1)
        self.assert_no_actual(result)

    def test_failed_estimated_call_keeps_receipt_and_never_retries(self):
        self.adapter.responses = [estimated(status='failed', text=None,
                                            error=dict(code='MODEL_API_ERROR', message='合成生成失败'))]
        self.approve()
        result = self.service.run(self.request)
        self.assertEqual(result['error']['message'], '合成生成失败')
        self.assertEqual(result['execution_trace'][0]['status'], 'failed')
        self.assertEqual(result['execution_trace'][0]['reported_output_tokens'], 250)
        self.assertEqual(len(self.adapter.calls), 1)
        self.assertEqual([row['attempt'] for row in self.events('call_started')], [1])
        self.assertAlmostEqual(self.events('course_usage')[0]['simulated_cumulative_cost_usd'], .000555)
        self.assert_no_actual(result)

    def test_no_planner_or_retries_allowed_by_factory(self):
        for setting in ('planner', 'receipts', 'retry', 'bool_retry'):
            with self.subTest(setting=setting):
                self.setUp()
                if setting == 'planner':
                    self.service.policy.planner = ExtraCall('demo-model-a', 0, 0)
                elif setting == 'receipts':
                    self.service.planner_receipts = lambda request: []
                else:
                    self.service.policy.max_retries = False if setting == 'bool_retry' else 1
                with self.assertRaises(ContractError):
                    self.approve()
                self.assertIsNone(self.service.course_execution)
                self.assertFalse(self.adapter.calls)

    def test_configuration_rechecked_before_upstream_calls(self):
        for setting in ('planner', 'receipts', 'retry'):
            with self.subTest(setting=setting):
                self.setUp()
                self.approve()
                if setting == 'planner':
                    self.service.policy.planner = ExtraCall('demo-model-a', 0, 0)
                elif setting == 'receipts':
                    self.service.planner_receipts = Mock(return_value=[])
                else:
                    self.service.policy.max_retries = 1
                self.service.analyze = Mock()
                result = self.service.run(self.request)
                self.assertEqual(result['status'], 'failed')
                self.service.analyze.assert_not_called()
                if setting == 'receipts':
                    self.service.planner_receipts.assert_not_called()
                self.assertFalse(self.adapter.calls)
                self.assert_no_actual(result)

    def test_standalone_strict_planner_and_retry_preflight(self):
        self.approve()
        for changes in (dict(planner_started=True), dict(planner_receipts=[load('07_')]),
                        dict(planner_receipts=None)):
            result = self.standalone(**changes)
            self.assertEqual(result['status'], 'failed')
            self.assert_no_actual(result)
        self.service.policy.max_retries = 1
        self.assertEqual(self.standalone()['status'], 'failed')
        self.assertFalse(self.adapter.calls)

    def test_course_permission_rechecked_before_each_call(self):
        self.approve()
        original = self.adapter.call_llm
        def call(**kwargs):
            result = original(**kwargs)
            self.service.policy.max_retries = 1
            return result
        self.adapter.call_llm = call
        result = self.standalone()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(len(self.adapter.calls), 1)
        self.assert_no_actual(result)

    def test_runtime_context_recount_stops_before_first_or_second_call(self):
        for counts, expected_calls in (([9000], 0), ([10, 9000], 1)):
            with self.subTest(counts=counts):
                self.setUp()
                self.approve()
                counter = iter(counts)
                self.service.count_input_tokens = lambda mid, messages: next(counter)
                result = self.service.run(self.request)
                self.assertEqual(result['error']['code'], 'CONTEXT_TOO_SMALL')
                self.assertEqual(len(self.adapter.calls), expected_calls)
                self.assert_no_actual(result)

    def test_runtime_budget_reserves_pending_steps_and_generation_cap(self):
        self.approve()
        self.request['constraints']['budget_usd'] = .002
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertFalse(self.adapter.calls)
        self.assert_no_actual(result)

    def test_simulated_cost_not_zero_spent_controls_next_step_budget(self):
        self.approve()
        self.request['constraints']['budget_usd'] = .006
        self.adapter.responses = [estimated(input_tokens=7500, output_tokens=500)]
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertEqual(len(self.adapter.calls), 1)
        self.assert_no_actual(result)
        self.assertAlmostEqual(self.events('course_usage')[0]['simulated_cost_usd'], .00475)

    def test_estimated_budget_overshoot_keeps_null_actual_and_receipt(self):
        self.approve()
        self.adapter.responses = [estimated(output_tokens=100000)]
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertEqual(len(self.adapter.calls), 1)
        self.assertEqual(result['execution_trace'][0]['reported_output_tokens'], 100000)
        self.assertFalse(self.events('course_usage')[0]['budget_guard']['within_budget'])
        self.assert_no_actual(result)

    def test_zero_price_still_limited_by_calls_and_tokens(self):
        for limit in (dict(max_calls=1), dict(max_total_tokens=1300)):
            with self.subTest(limit=limit):
                self.setUp()
                for model in self.service.models:
                    model['pricing'] = dict(input_usd_per_1m=0, output_usd_per_1m=0)
                self.approve(**limit)
                result = self.standalone()
                self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
                self.assertEqual(len(self.adapter.calls), 1)
                self.assert_no_actual(result)

    def test_token_cap_preflight_and_reported_overshoot(self):
        for limit, receipt, expected_calls in ((1, estimated(), 0),
                                               (1100, estimated(input_tokens=1500), 1)):
            with self.subTest(limit=limit):
                self.setUp()
                self.adapter.responses = [receipt]
                self.approve(max_total_tokens=limit)
                result = self.service.run(self.request)
                self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
                self.assertEqual(len(self.adapter.calls), expected_calls)
                self.assert_no_actual(result)

    def test_zero_token_receipts_still_consume_call_allowance(self):
        self.adapter.responses = [estimated(input_tokens=0, output_tokens=0)]
        self.approve(max_calls=1)
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertEqual(len(self.adapter.calls), 1)
        self.assertEqual(self.events('course_usage')[0]['simulated_cumulative_tokens'], 0)
        self.assert_no_actual(result)

    def test_allowance_shared_across_requests_and_cannot_be_reset_by_factory(self):
        self.approve(max_calls=2)
        self.assertEqual(self.service.run(self.request)['status'], 'completed')
        with self.assertRaises(ContractError):
            self.approve()
        self.request['request_id'] += '-next'
        result = self.service.run(self.request)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertEqual(len(self.adapter.calls), 2)
        self.assert_no_actual(result)

    def test_inflight_token_reservations_cannot_oversubscribe(self):
        self.approve(max_total_tokens=1500)
        permission = self.service.course_execution
        reservation = permission.reserve(self.adapter, self.service.policy, 10, 1024)
        with self.assertRaises(ContractError):
            permission.reserve(self.adapter, self.service.policy, 10, 1024)
        snapshot = permission.settle(reservation, 110, 250)
        self.assertEqual(snapshot['calls'], 1)
        self.assertEqual(snapshot['reserved_tokens'], 0)
        self.assertEqual(snapshot['total_tokens'], 360)
        permission.reserve(self.adapter, self.service.policy, 10, 1024)

    def test_factory_validates_identity_and_limits(self):
        with self.assertRaises(ContractError):
            create_course_service(self.service, trusted_adapter=EstimatedAdapter())
        for field in ('max_total_tokens', 'max_calls'):
            for value in (0, -1, True, 1.5, '16', None):
                with self.subTest(field=field, value=value), self.assertRaises(ContractError):
                    self.approve(**{field: value})
        self.assertIsNone(self.service.course_execution)

    def test_real_composition_keeps_algorithms_and_catalog_prices(self):
        from syh.team_integration import compose_service
        from yjr.src.model_catalog.catalog import Catalog
        from yjr.src.optimizer.constraints import is_feasible

        class Planner:
            def analyze(self, request):
                plan = load('02_')
                plan['request_id'] = request['request_id']
                return plan

        class Predictor:
            model_ids = ['demo-model-a']
            predictor_version = '课程测试注入预测值'
            def predict(self, text, model_ids, **kwargs):
                return {mid: 4000 if text == load('02_')['direct_task']['instruction'] else 20
                        for mid in model_ids}

        adapter = EstimatedAdapter()
        adapter.model_id = 'demo-model-a'
        adapter.count_input_tokens = lambda mid, messages: 10
        service = compose_service(
            ly_client=Planner(), predictor=Predictor(), adapter=adapter, models=[load('03_')[0]],
            base_prompt=lambda task, prompt: task['instruction'],
            messages_for_prompt=lambda text: [{'role': 'user', 'content': text}],
            build_messages=self.service.build_messages, policy=self.service.policy)
        before = (service.analyze, service.filter_candidates, service.predict_tokens,
                  service.build_messages, service.count_input_tokens, service.is_feasible)
        create_course_service(service, trusted_adapter=adapter)
        self.assertEqual(before, (service.analyze, service.filter_candidates, service.predict_tokens,
                                 service.build_messages, service.count_input_tokens, service.is_feasible))
        self.assertIsInstance(service.filter_candidates.__self__, Catalog)
        self.assertIs(service.is_feasible, is_feasible)
        result = service.run(self.request)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['selected_plan'], 'split')
        self.assertEqual([call['subtask_id'] for call in adapter.calls], ['T1', 'T2'])
        self.assert_no_actual(result)


if __name__ == '__main__':
    main()
