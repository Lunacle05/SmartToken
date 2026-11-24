from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import tempfile
import os
import sys
import types
from unittest.mock import patch
from threading import Event
import unittest
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.src.contracts import ContractError
from syh.src.mocks import load, mock_service
from syh.src.optimizer.costs import ExtraCall
from syh.src.run_store import SQLiteRunStore
from syh.src.reconcile import reconcile
from syh.src.workflow_runner.runner import execute_plan


class ReliabilityTests(unittest.TestCase):
    def test_reconciliation_recomputes_each_call_and_total(self):
        service = mock_service()
        result = service.run(load('01_'))
        self.assertTrue(reconcile(result, service.models)['complete_actual_usage'])
        for mutate in (lambda r: r.update(actual_total_cost_usd=0),
                       lambda r: r['execution_trace'][0].update(actual_input_tokens=999),
                       lambda r: r.update(actual_overhead_cost_usd=.1)):
            bad = deepcopy(result); mutate(bad)
            with self.assertRaises(ContractError): reconcile(bad, service.models)

    def test_unknown_accounting_cannot_be_reported_as_zero(self):
        service = mock_service(); service.adapter.responses = [load('08_')]
        result = service.run(load('01_'))
        self.assertFalse(reconcile(result, service.models)['complete_actual_usage'])
        result['actual_total_cost_usd'] = 0
        with self.assertRaises(ContractError): reconcile(result, service.models)

    def test_catalog_is_snapshotted_before_upstream_changes(self):
        service = mock_service()
        original = service.analyze
        def analyze(request):
            service.models[0]['pricing']['output_usd_per_1m'] = 2000
            return original(request)
        service.analyze = analyze
        result = service.run(load('01_'))
        self.assertAlmostEqual(result['actual_total_cost_usd'], .00111)
        snapshot = next(e for e in service.run_store.inspect('demo-001')['events'] if e['kind'] == 'catalog_snapshot')['models']
        self.assertTrue(reconcile(result, snapshot)['accounting_consistent'])

    def test_runtime_factory_persists_and_unconfigured_returns_503(self):
        from syh.app.runtime_api import create_application
        with patch.dict(os.environ, {'SMARTTOKEN_SERVICE_FACTORY':''}):
            client = TestClient(create_application())
            self.assertEqual(client.post('/api/v1/run', json=load('01_')).status_code, 503)
        with tempfile.TemporaryDirectory() as tmp:
            module = types.ModuleType('_syh_test_factory')
            module.create_service = mock_service
            with patch.dict(sys.modules, {'_syh_test_factory': module}), patch.dict(os.environ, {
                'SMARTTOKEN_SERVICE_FACTORY':'_syh_test_factory:create_service',
                'SMARTTOKEN_RUN_DB':str(Path(tmp)/'run.db')}):
                result = TestClient(create_application()).post('/api/v1/run', json=load('01_')).json()
                replay = TestClient(create_application()).post('/api/v1/run', json=load('01_')).json()
                self.assertEqual(result, replay)
                self.assertEqual(result['status'], 'completed')

    def test_completed_request_is_cached_and_immutable(self):
        service, request = mock_service(), load('01_')
        original = service.run(request)
        altered = deepcopy(original)
        original['execution_trace'].clear()
        self.assertEqual(service.run(request), altered)
        self.assertEqual(len(service.adapter.calls), 2)

    def test_changed_request_id_payload_returns_http_conflict(self):
        service, request = mock_service(), load('01_')
        client = TestClient(create_app(service))
        self.assertEqual(client.post('/api/v1/run', json=request).json()['status'], 'completed')
        request['generation']['temperature'] = .5
        response = client.post('/api/v1/run', json=request)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['code'], 'REQUEST_ID_CONFLICT')
        self.assertEqual(len(service.adapter.calls), 2)

    def test_sqlite_restart_reuses_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'runs.db'
            first = mock_service(); first.run_store = SQLiteRunStore(path)
            expected = first.run(load('01_'))
            second = mock_service(); second.run_store = SQLiteRunStore(path)
            self.assertEqual(second.run(load('01_')), expected)
            self.assertEqual(second.adapter.calls, [])
            journal = second.run_store.inspect('demo-001')
            self.assertEqual(journal['state'], 'finished')
            self.assertEqual(sum(e['kind']=='call_started' for e in journal['events']), 2)

    def test_concurrent_sqlite_services_only_one_executes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'runs.db'
            first, second = mock_service(), mock_service()
            first.run_store, second.run_store = SQLiteRunStore(path), SQLiteRunStore(path)
            entered, release = Event(), Event()
            old = first.analyze
            def analyze(request):
                entered.set()
                if not release.wait(5): raise TimeoutError('test coordination')
                return old(request)
            first.analyze = analyze
            with ThreadPoolExecutor(2) as pool:
                job = pool.submit(first.run, load('01_'))
                self.assertTrue(entered.wait(5))
                try:
                    result = second.run(load('01_'))
                    self.assertEqual(result['error']['code'], 'RUN_IN_PROGRESS')
                    self.assertEqual(second.adapter.calls, [])
                finally:
                    release.set()
                self.assertEqual(job.result()['status'], 'completed')

    def test_interrupted_claim_never_auto_replays(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteRunStore(Path(tmp)/'runs.db')
            request = load('01_')
            store.claim(request)
            store.append(request['request_id'], {'kind':'call_started','subtask_id':'T1'})
            service = mock_service(); service.run_store = SQLiteRunStore(store.path)
            self.assertEqual(service.run(request)['error']['code'], 'RUN_IN_PROGRESS')
            self.assertEqual(service.adapter.calls, [])

    def test_failure_with_unknown_usage_is_also_cached(self):
        service = mock_service(); service.adapter.responses = [load('08_')]
        first = service.run(load('01_'))
        self.assertEqual(service.run(load('01_')), first)
        self.assertIsNone(first['actual_total_cost_usd'])
        self.assertEqual(len(service.adapter.calls), 1)

    def test_final_database_write_failure_blocks_retry(self):
        service = mock_service()
        service.run_store.finish = lambda *a: (_ for _ in ()).throw(OSError('disk full'))
        with self.assertRaises(OSError): service.run(load('01_'))
        self.assertEqual(service.run(load('01_'))['error']['code'], 'RUN_IN_PROGRESS')
        self.assertEqual(len(service.adapter.calls), 2)

    def test_planner_bill_survives_upstream_failure(self):
        for stage in ('analyze', 'predict_tokens'):
            service = mock_service()
            service.policy.planner = ExtraCall('demo-model-a', 110, 250)
            service.planner_receipts = lambda r: [dict(load('07_'), subtask_id='PLANNER')]
            setattr(service, stage, lambda *a: (_ for _ in ()).throw(RuntimeError('failed')))
            result = service.run(load('01_'))
            self.assertEqual(result['status'], 'failed')
            self.assertAlmostEqual(result['actual_total_cost_usd'], .000555)
            self.assertEqual(len(result['overhead_trace']), 1)
            self.assertEqual(service.adapter.calls, [])

    def test_missing_or_bad_planner_receipt_is_unknown_not_free(self):
        for receipts in ([], [None], [dict(load('07_'), model_id='missing')]):
            service = mock_service(); service.policy.planner = ExtraCall('demo-model-a', 110, 250)
            service.planner_receipts = lambda r: receipts
            result = service.run(load('01_'))
            self.assertIsNone(result['actual_total_cost_usd'])
            self.assertIsNone(result['actual_overhead_cost_usd'])
            self.assertEqual(service.adapter.calls, [])

    def test_pending_cost_reserved_before_first_call(self):
        service, request = mock_service(), load('01_')
        request['constraints']['budget_usd'] = .004
        result = service.run(request)
        self.assertEqual(result['error']['code'], 'BUDGET_EXCEEDED')
        self.assertEqual(service.adapter.calls, [])

    def test_merge_requires_enforced_cap_and_reserves_it(self):
        for cap in (None, 20000):
            service = mock_service(); service.policy.merge = ExtraCall('demo-model-a', 110, 250)
            service.adapter.merge_max_output_tokens = cap
            result = service.run(load('01_'))
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(service.adapter.calls, [])

    def test_audit_failure_after_call_never_creates_second_charge(self):
        service, request = mock_service(), load('01_')
        service.run(request)
        decision = service.last_decision
        def audit(row):
            if row['kind'] == 'execution': raise TypeError('audit failure')
        service.adapter.calls.clear()
        result = execute_plan(request, decision, task_plan=load('02_'), models=load('03_'),
                              adapter=service.adapter, build_messages=service.build_messages,
                              count_input_tokens=service.count_input_tokens, policy=service.policy, audit=audit)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(len(result['execution_trace']), 1)
        self.assertAlmostEqual(result['actual_total_cost_usd'], .000555)


if __name__ == '__main__':
    unittest.main()
