"""Deployment regression checks for configuration, CLI persistence and failure."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from syh.server import main
from syh.src.mocks import load


class ServerTests(unittest.TestCase):
    def invoke(self, args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(args)
        return code, json.loads(output.getvalue())

    def test_check_does_not_create_real_journal_or_call_model(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'runs.sqlite3'
            with patch.dict(os.environ, {'SMARTTOKEN_RUN_DB': str(database)}):
                code, report = self.invoke(['check', '--mock'])
            self.assertEqual(code, 0)
            self.assertTrue(report['passed'])
            self.assertFalse(report['model_calls_verified'])
            self.assertFalse(database.exists())

    def test_missing_real_factory_fails_and_does_not_leak_errors(self):
        with patch.dict(os.environ, {'SMARTTOKEN_SERVICE_FACTORY': ''}):
            code, report = self.invoke(['check'])
        self.assertEqual(code, 1)
        self.assertEqual(report['stage'], 'configuration')
        with patch('syh.server.load_service', side_effect=RuntimeError('secret-token')):
            _, report = self.invoke(['check'])
        self.assertNotIn('secret-token', json.dumps(report))

    def test_run_cli_reuses_durable_result_and_rejects_changed_request(self):
        with tempfile.TemporaryDirectory() as directory:
            request_path = Path(directory) / 'request.json'
            request = load('01_')
            request_path.write_text(json.dumps(request), encoding='utf-8')
            with patch.dict(os.environ, {'SMARTTOKEN_RUN_DB': str(Path(directory) / 'runs.sqlite3')}):
                args = ['run', '--mock', '--request', str(request_path)]
                code, first = self.invoke(args)
                self.assertEqual(code, 0)
                self.assertTrue(first['accounting']['journal_consistent'])
                with patch('syh.src.mocks.MockAdapter.call_llm', side_effect=AssertionError('replayed')):
                    self.assertEqual(self.invoke(args), (0, first))
                request['constraints']['budget_usd'] = .04
                request_path.write_text(json.dumps(request), encoding='utf-8')
                code, changed = self.invoke(args)
                self.assertEqual(code, 2)
                self.assertEqual(changed['result']['error']['code'], 'REQUEST_ID_CONFLICT')
