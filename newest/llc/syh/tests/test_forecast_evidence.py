import unittest
from copy import deepcopy
from pathlib import Path
import json


class ForecastEvidenceTests(unittest.TestCase):
    def test_report_uses_historical_tokens_without_claiming_new_execution(self):
        from syh.evaluate_forecasts import evaluate
        bundle=json.loads((Path(__file__).resolve().parents[1]/'data/offline/bundle.json').read_text(encoding='utf-8'))
        result=evaluate(bundle)
        self.assertEqual(result['token_prediction']['record_count'],len(bundle['samples'])*len(bundle['models']))
        self.assertIsNone(result['new_task_actual_tokens'])
        self.assertIsNone(result['split_end_to_end_quality'])
        self.assertEqual(result['inference_api_calls'],0)
        self.assertIn('mae',result['token_prediction']['output'])
        self.assertIn('mean_baseline_mae',result['token_prediction']['output'])

    def test_heldout_token_outcomes_do_not_change_route_selection(self):
        from syh.evaluate_forecasts import evaluate
        bundle=json.loads((Path(__file__).resolve().parents[1]/'data/offline/bundle.json').read_text(encoding='utf-8'))
        before=evaluate(bundle)
        altered=deepcopy(bundle)
        for sample in altered['samples']:
            for outcome in sample['outcomes'].values():
                outcome.update(input_tokens=999999,output_tokens=888888,score=0,cost=500)
        after=evaluate(altered)
        identity=lambda report:[(r['sample_id'],r['preference'],r['model_id']) for r in report['routing_records']]
        self.assertEqual(identity(before),identity(after))
        self.assertNotEqual(before['token_prediction']['output']['mae'],after['token_prediction']['output']['mae'])
