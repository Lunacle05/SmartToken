"""Reference quotes travel through preview without changing the runnable pool."""
import unittest
from pathlib import Path
from syh.src.optimizer.costs import CostPolicy
from syh.src.service import RunService
from syh.src.reference_model_pool import load_reference_model_pool

ROOT=Path(__file__).resolve().parents[2]


class ReferenceQuotePipeline(unittest.TestCase):
    def test_preview_contains_reference_comparison_but_no_external_execution(self):
        model=dict(model_id='qwen3-8b',provider='course_mock',callable=True,
                   input_modalities=['text'],context_window_tokens=8192,supports_tools=False,
                   pricing=dict(input_usd_per_1m=0,output_usd_per_1m=0),quality_scores={},
                   quality_source=None,price_date='2026-11-22')
        request=dict(schema_version='1.0',request_id='quote-integration-001',original_prompt='推荐冰淇淋',
                     constraints=dict(budget_usd=.05,quality_priority='balanced',max_subtasks=4,
                                      allow_split=True),
                     generation=dict(temperature=.2,max_output_tokens=128))
        task=dict(subtask_id='DIRECT',instruction='推荐冰淇淋',dimensions=[],dimension_confidence={},
                  depends_on=[],input_refs=['original_prompt'],output_type='text')
        def analyze(req):
            return dict(schema_version='1.0',request_id=req['request_id'],direct_task=task,subtasks=[])
        def candidates(plan):
            return dict(schema_version='1.0',request_id=plan['request_id'],
                        eligible_models={'DIRECT':['qwen3-8b']},rejected=[])
        def predictions(plan,candidate,generation):
            return dict(schema_version='1.0',request_id=plan['request_id'],predictor_version='fake_for_test',
                        predictions=[dict(subtask_id='DIRECT',model_id='qwen3-8b',input_tokens_est=120,
                                          output_tokens_est=600)])
        service=RunService(analyze=analyze,filter_candidates=candidates,predict_tokens=predictions,
                           models=[model],adapter=object(),build_messages=lambda *a: [],
                           count_input_tokens=lambda *a: 120,
                           policy=CostPolicy(input_includes_context=False,allow_unknown_quality=True))
        service.reference_model_pool=load_reference_model_pool(ROOT/'yjr/configs/models.json')
        result=service.preview_routes(request)
        self.assertEqual(result['callable_model_count'],1)
        self.assertTrue(result['reference_quote_comparison'])
        self.assertEqual(len(result['reference_model_pool']),7)
        self.assertTrue(all(s['model_id']=='qwen3-8b' for route in result['routes'] for s in route['steps']))
        self.assertTrue(all(q['callable'] is False for q in result['reference_model_pool']))
        self.assertEqual(result['reference_quote_comparison'][0]['plan_type'],'direct')
        self.assertEqual(len(result['reference_quote_comparison'][0]['single_model_quotes']),7)

if __name__=='__main__':
    unittest.main()
