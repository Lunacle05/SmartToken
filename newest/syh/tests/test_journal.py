import contextlib
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from syh.runs import main
from syh.src.contracts import ContractError
from syh.src.mocks import load, mock_service
from syh.src.optimizer.costs import ExtraCall
from syh.src.reconcile import reconcile
from syh.src.run_store import SQLiteRunStore


class JournalTests(unittest.TestCase):
    def test_planner_task_and_merge_attempts_match_receipts(self):
        service = mock_service()
        service.policy.planner = ExtraCall('demo-model-a', 110, 250)
        service.policy.merge = ExtraCall('demo-model-a', 110, 250)
        service.planner_receipts = lambda r: [dict(load('07_'), subtask_id='PLANNER')]
        result = service.run(load('01_'))
        events = service.run_store.inspect('demo-001')['events']
        report = reconcile(result, service.models, events=events)
        self.assertTrue(report['journal_consistent'])
        self.assertEqual(report['recorded_attempts'], 4)

    def test_missing_duplicate_or_changed_journal_entries_are_detected(self):
        service = mock_service(); result = service.run(load('01_'))
        events = service.run_store.inspect('demo-001')['events']
        def index(rows, kind):
            return next(i for i, row in enumerate(rows) if row['kind'] == kind)
        changes = [lambda rows: rows.pop(index(rows, 'execution')),
                   lambda rows: rows.insert(index(rows, 'call_started') + 1, deepcopy(rows[index(rows, 'call_started')])),
                   lambda rows: rows[index(rows, 'execution')].update(actual_cost_usd=0),
                   lambda rows: rows[index(rows, 'result')].update(status='failed'),
                   lambda rows: rows[index(rows, 'call_started')].update(request_id='another-request'),
                   lambda rows: rows[index(rows, 'call_started')].update(attempt=2),
                   lambda rows: rows.pop(index(rows, 'catalog_snapshot'))]
        for change in changes:
            with self.subTest(change=change):
                bad = deepcopy(events); change(bad)
                with self.assertRaises(ContractError): reconcile(result, service.models, events=bad)

    def test_forged_zero_total_cannot_hide_a_recorded_attempt(self):
        service = mock_service(); result = service.run(load('01_'))
        events = service.run_store.inspect('demo-001')['events']
        fake = dict(result, execution_trace=[], actual_total_cost_usd=0)
        bad = [e for e in events if e['kind'] not in ('execution', 'result')]
        bad.append(dict(kind='result', **fake))
        self.assertTrue(reconcile(fake, service.models)['accounting_consistent'])
        with self.assertRaises(ContractError): reconcile(fake, service.models, events=bad)

    def test_unknown_receipt_is_journaled_but_not_complete_actual_usage(self):
        service = mock_service(); service.adapter.responses = [load('08_')]
        result = service.run(load('01_')); events = service.run_store.inspect('demo-001')['events']
        report = reconcile(result, service.models, events=events)
        self.assertTrue(report['journal_consistent'])
        self.assertFalse(report['complete_actual_usage'])
        result['execution_trace'][0]['actual_input_tokens'] = 0
        with self.assertRaises(ContractError): reconcile(result, service.models)

    def test_cli_returns_nonzero_for_unfinished_run_and_checks_finished_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'runs.sqlite3'
            service = mock_service(); service.run_store = SQLiteRunStore(path)
            service.run(load('01_'))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = main(['demo-001', '--database', str(path), '--reconcile'])
            self.assertEqual(status, 0)
            self.assertTrue(json.loads(out.getvalue())['accounting_check']['journal_consistent'])
            request = load('01_'); request['request_id'] = 'interrupted'
            service.run_store.claim(request)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = main(['interrupted', '--database', str(path), '--reconcile'])
            self.assertEqual(status, 2)
            self.assertEqual(json.loads(out.getvalue())['accounting_check']['error']['code'], 'RUN_IN_PROGRESS')


if __name__ == '__main__':
    unittest.main()
