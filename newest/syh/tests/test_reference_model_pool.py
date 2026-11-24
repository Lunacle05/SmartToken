import json
import tempfile
import unittest
from pathlib import Path

from syh.src.reference_model_pool import load_reference_model_pool


class ReferencePoolTest(unittest.TestCase):
    def test_only_reference_prices_are_exposed(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / 'yjr_ref.json'
            file.write_text(json.dumps({'models': [{'model_id': 'demo-priced-model',
                'provider': 'historical_provider', 'price_date': '2026-11-01',
                'pricing': {'input_usd_per_1m': 1.25, 'output_usd_per_1m': 2.5}}]}))
            catalog = load_reference_model_pool(file)
            self.assertEqual(len(catalog), 1)
            self.assertFalse(catalog[0]['callable'])
            self.assertEqual(catalog[0]['input_usd_per_1m'], 1.25)
            self.assertEqual(catalog[0]['output_usd_per_1m'], 2.5)

    def test_rejects_invalid_or_unpriced_catalogue(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / 'bad.json'
            file.write_text(json.dumps({'models': [{'model_id':'no-price'}]}))
            with self.assertRaises(ValueError):
                load_reference_model_pool(file)
            file.write_text(json.dumps({'models': [{'model_id':'bad',
                'pricing': {'input_usd_per_1m': -1, 'output_usd_per_1m': 3}}]}))
            with self.assertRaises(ValueError):
                load_reference_model_pool(file)


    def test_reference_model_does_not_enter_executable_routes(self):
        from syh.src.service import RunService
        request = {'schema_version':'1.0','request_id':'ref-pool-case',
            'original_prompt':'推荐三个口味',
            'constraints':{'budget_usd':0.05,'quality_priority':'balanced',
                'max_subtasks':4,'allow_split':True},
            'generation':{'temperature':0.2,'max_output_tokens':100}}
        task={'subtask_id':'DIRECT','instruction':'推荐三个口味','dimensions':[],
            'dimension_confidence':{},'depends_on':[],
            'input_refs':['original_prompt'],'output_type':'text'}
        plan={'schema_version':'1.0','request_id':'ref-pool-case',
            'direct_task':task,'subtasks':[]}
        model={'model_id':'qwen3-8b','provider':'course_mock','callable':True,
            'input_modalities':['text'],'context_window_tokens':8192,
            'supports_tools':False,'quality_scores':{},'quality_source':None,
            'price_date':'2026-11-22',
            'pricing':{'input_usd_per_1m':0,'output_usd_per_1m':0}}
        candidates={'schema_version':'1.0','request_id':'ref-pool-case',
                    'eligible_models':{'DIRECT':['qwen3-8b']}}
        prediction={'schema_version':'1.0','request_id':'ref-pool-case',
            'predictor_version':'fixture','predictions':[{'subtask_id':'DIRECT',
            'model_id':'qwen3-8b','input_tokens_est':20,'output_tokens_est':120}]}
        service=RunService(analyze=lambda r:plan,
            filter_candidates=lambda p:candidates,
            predict_tokens=lambda p,c,g:prediction,models=[model],adapter=object(),
            build_messages=lambda *a:[],count_input_tokens=lambda *a:20)
        service.reference_model_pool=[{'model_id':'reference-model',
            'input_usd_per_1m':1.25,'output_usd_per_1m':2.5,
            'callable':False,'source':'configured_yjr_reference'}]
        result=service.preview_routes(request)
        self.assertEqual(result['routes'][0]['steps'][0]['model_id'],'qwen3-8b')
        self.assertEqual(result['routes'][0]['cost_basis'],'local_compute_unpriced')
        self.assertEqual(result['reference_model_pool'][0]['model_id'],'reference-model')
        self.assertEqual(result['callable_model_count'],1)


if __name__ == '__main__':
    unittest.main()
