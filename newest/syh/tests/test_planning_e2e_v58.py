"""In-process HTTP E2E: route planning, top3 and no model API execution."""
import unittest
from pathlib import Path
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.src.service import RunService
from syh.src.optimizer.costs import CostPolicy
from syh.src.reference_model_pool import load_reference_model_pool
from syh.tests.test_planning_only_routing import plan, predictions, request

ROOT = Path(__file__).resolve().parents[2]

class PlanningOnlyHTTPTests(unittest.TestCase):
    def test_routes_top3_budget_provenance_and_execution_refusal(self):
        models = load_reference_model_pool(ROOT / 'yjr/configs/models.json')
        counts = {'predict': 0, 'provider': 0}
        class NeverCall:
            def call_llm(self, **kwargs):
                counts['provider'] += 1
                raise AssertionError('Never call task model')
        def predict(*args):
            counts['predict'] += 1
            return predictions()
        service = RunService(
            analyze=lambda req: plan(),
            filter_candidates=lambda _: (_ for _ in ()).throw(AssertionError('No execution filter')),
            predict_tokens=predict, models=[], adapter=NeverCall(),
            build_messages=lambda *a: [], count_input_tokens=lambda *a: 0,
            policy=CostPolicy(allow_unknown_quality=True))
        service.reference_model_pool = models
        service.planning_only = True
        service.planning_baseline_model_id = 'qwen3-8b'
        with TestClient(create_app(service=service)) as client:
            routes_response = client.post('/api/v1/routes', json=request())
            refusal = client.post('/api/v1/run', json=request())
        self.assertEqual(routes_response.status_code, 200)
        self.assertEqual(refusal.status_code, 409)
        self.assertEqual(refusal.json()['error']['code'], 'PLANNING_ONLY_NO_EXECUTION')
        self.assertEqual(counts['predict'], 1)
        self.assertEqual(counts['provider'], 0)
        body = routes_response.json()
        self.assertEqual(body['status'], 'ready')
        self.assertTrue(body['planning_only'])
        self.assertFalse(body['execution_available'])
        self.assertEqual(body['evidence_coverage_summary']['numeric_evidence_any_source'], 48)
        self.assertEqual(body['evidence_coverage_summary']['not_yet_quantified_slots'], 8)
        self.assertEqual(len(body['recommendations']), 3)
        for recommendation in body['recommendations']:
            route = recommendation['route']
            self.assertEqual(route['comparison_method'], 'normalized_step_evidence_then_objective_no_fixed_split_bias')
            top3 = body['candidate_top3_by_preference'][recommendation['preference']]['candidates_by_task']
            self.assertEqual(set(top3), {s['subtask_id'] for s in route['steps']})
            for step in route['steps']:
                shortlist = top3[step['subtask_id']]
                self.assertLessEqual(len(shortlist), 3)
                self.assertEqual(shortlist[0]['model_id'], step['model_id'])
                self.assertTrue(shortlist[0]['is_selected'])
                self.assertTrue(all('estimated_cost_usd' in row for row in shortlist))
        self.assertEqual(len(body['candidate_model_evidence_by_plan_type']['direct']['DIRECT']), 7)
