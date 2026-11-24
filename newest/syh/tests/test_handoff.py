from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.handoff import main
from syh.examples.build_handoffs import build
from syh.src.contracts import ContractError
from syh.src.handoff import Handoff, FILES
from syh.src.mocks import FIXTURES, MockAdapter, mock_counter, mock_messages
from syh.src.optimizer.costs import CostPolicy


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.bundle = Handoff.load(FIXTURES)

    def cli(self, *args):
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = main(list(map(str, args)))
        return code, json.loads(stream.getvalue())

    def test_original_bundle_and_cli_validate(self):
        code, output = self.cli('validate', FIXTURES)
        self.assertEqual(code, 0)
        self.assertEqual(output['status'], 'validated')
        self.assertEqual(len(output['source_sha256']), 8)

    def test_run_requires_explicit_mock_and_default_quality_is_closed(self):
        self.assertEqual(self.cli('run', FIXTURES)[0], 2)
        code, output = self.cli('optimize', FIXTURES)
        self.assertEqual(code, 1)
        self.assertEqual(output['OptimizationDecision.json']['status'], 'infeasible')

    def test_mock_execution_exports_without_touching_input(self):
        before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in FIXTURES.glob('*.json')}
        with tempfile.TemporaryDirectory() as directory:
            code, report = self.cli('run', FIXTURES, '--mock', '--output-dir', directory)
            self.assertEqual(code, 0)
            self.assertTrue(report['mock'])
            result = json.loads((Path(directory)/'RunResult.json').read_text(encoding='utf-8'))
            self.assertAlmostEqual(result['actual_total_cost_usd'], .00111)
            rows = [json.loads(s) for s in (Path(directory)/'calls.mock.jsonl').read_text(encoding='utf-8').splitlines()]
            # Metadata events are an additive audit extension, not execution calls.
            self.assertEqual([r['kind'] for r in rows if not r['kind'].endswith('_metadata')],
                             ['catalog_snapshot','decision','call_started','execution','call_started','execution','result'])
            self.assertEqual([r['kind'] for r in rows if r['kind'].endswith('_metadata')],
                             ['execution_metadata','prediction_metadata'])
        self.assertEqual(before, {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in FIXTURES.glob('*.json')})

    def test_supplied_failure_stops_with_unknown_cost(self):
        code, report = self.cli('run', FIXTURES, '--mock', '--mock-failure')
        self.assertEqual(code, 1)
        self.assertIsNone(report['RunResult.json']['actual_total_cost_usd'])
        self.assertEqual(report['mock_call_count'], 1)

    def test_missing_file_duplicate_key_and_nonfinite_json(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            self.assertEqual(self.cli('validate', directory)[0], 2)
            for key, filename in FILES.items():
                (directory/filename).write_text(json.dumps(self.bundle.data[key]), encoding='utf-8')
            file = directory/FILES['request']
            for text in ('{"request_id":"a","request_id":"b"}', '{"x":NaN}', '{"x":1e999}', '{', '[]'):
                file.write_text(text, encoding='utf-8')
                self.assertEqual(self.cli('validate', directory)[0], 2)

    def test_mismatches_and_bad_shapes_rejected_before_execution(self):
        original = deepcopy(self.bundle.data)
        for mutate in (
            lambda d: d['plan'].update(request_id='wrong'),
            lambda d: d['predictions']['predictions'].pop(),
            lambda d: d['success'].update(model_id='other'),
            lambda d: d['request'].update(constraints=[]),
            lambda d: d['candidates'].update(eligible_models=None),
            lambda d: d['models'][0]['quality_scores'].update(math=float('nan')),
            lambda d: d['failure'].update(input_tokens=0),
            lambda d: d['call_input'].update(messages=[]),
            lambda d: d['call_input']['generation'].update(temperature=.7),
        ):
            self.bundle.data = deepcopy(original)
            mutate(self.bundle.data)
            with self.assertRaises(ContractError):
                self.bundle.validate()

    def test_replay_cannot_silently_accept_new_prompt(self):
        adapter = MockAdapter()
        service = self.bundle.service(adapter=adapter, build_messages=mock_messages, count_input_tokens=mock_counter,
                                      policy=CostPolicy(allow_unknown_quality=True))
        request = deepcopy(self.bundle.data['request'])
        request['original_prompt'] = 'a different task'
        self.assertEqual(service.run(request)['status'], 'failed')
        self.assertEqual(adapter.calls, [])

    def test_five_distinct_complex_handoffs_and_simple_direct_via_api(self):
        with tempfile.TemporaryDirectory() as directory:
            paths = build(directory)
            self.assertEqual(len(paths), 6)
            prompts, sizes = set(), set()
            for path in paths:
                bundle = Handoff.load(path)
                prompts.add(bundle.data['request']['original_prompt'])
                sizes.add(len(bundle.data['plan']['subtasks']))
                adapter = MockAdapter([bundle.data['success']] * 4)
                service = bundle.service(adapter=adapter, build_messages=mock_messages, count_input_tokens=mock_counter,
                                         policy=CostPolicy(allow_unknown_quality=True))
                result = TestClient(create_app(service)).post('/api/v1/run', json=bundle.data['request']).json()
                self.assertEqual(result['status'], 'completed')
                self.assertEqual(result['selected_plan'], 'direct' if not bundle.data['plan']['subtasks'] else 'split')
                self.assertIn('[MOCK ONLY:', result['final_answer'])
            self.assertEqual(len(prompts), 6)
            self.assertEqual(sizes, {0, 2, 3, 4})


if __name__ == '__main__':
    unittest.main()
