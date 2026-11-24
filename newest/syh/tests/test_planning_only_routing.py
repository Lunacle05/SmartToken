"""Regression: real YJR catalog participates in planning without API execution."""
import unittest
from copy import deepcopy
from pathlib import Path
from syh.src.reference_model_pool import load_reference_model_pool
from syh.src.planning_allocator import build_planning_routes
from syh.src.service import RunService
from syh.src.optimizer.costs import CostPolicy
from syh.src.contracts import ContractError
from syh.src.subtask_classification import enrich_subtask_dimensions

ROOT = Path(__file__).resolve().parents[2]


def request(priority='balanced', budget=.05):
    return dict(schema_version='1.0', request_id='plan-only-20261123',
        original_prompt='先整理数据，再分析数据，最后写报告',
        constraints=dict(budget_usd=budget, quality_priority=priority, allow_split=True,
                         max_subtasks=4),
        generation=dict(temperature=.2, max_output_tokens=128))


def task(sid, dims, deps=()):
    return dict(subtask_id=sid, instruction='Explain '+sid, dimensions=list(dims),
                dimension_confidence={}, depends_on=list(deps),
                input_refs=['original_prompt']+[f'{d}.output' for d in deps],
                output_type='text')


def plan():
    return dict(schema_version='1.0', request_id=request()['request_id'],
                direct_task=task('DIRECT',['reasoning']),
                subtasks=[task('T1',['reasoning']),task('T2',['knowledge'],['T1'])])


def predictions():
    return dict(schema_version='1.0',request_id=request()['request_id'],predictor_version='llc-test',
                predictions=[dict(subtask_id=sid,model_id='qwen3-8b',input_tokens_est=200,
                    output_tokens_est=100) for sid in ('DIRECT','T1','T2')])


class PlanningCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool = load_reference_model_pool(ROOT/'yjr/configs/models.json')

    def test_frozen_yjr_snapshot_verified_by_exact_crlf_reconstruction(self):
        self.assertEqual(len(self.pool), 7)
        self.assertTrue(all(m['quality_evidence_verified'] for m in self.pool))
        self.assertTrue(all(m['callable'] is False for m in self.pool))
        self.assertTrue(all(m['quality_integrity_reason'].endswith('CRLF_RECONSTRUCTED')
                            for m in self.pool))

    def test_three_preferences_select_honestly_from_noncallable_models(self):
        p=request();out=build_planning_routes(p,plan(),predictions(),self.pool,
                                              baseline_model_id='qwen3-8b')
        self.assertTrue(out['planning_only'])
        self.assertEqual(out['planning_model_count'],7)
        strategies={r['preference']:r['route'] for r in out['recommendations']}
        # Both topology alternatives must compete by measured evidence and
        # budget; Split can no longer win by a fixed priority constant.
        self.assertEqual(strategies['cost_first']['plan_type'],'direct')
        self.assertEqual(strategies['balanced']['plan_type'],'direct')
        self.assertEqual(strategies['quality_first']['plan_type'],'direct')
        # V5.8.4 fixes the former evidence-first ordering: the cheapest
        # capability-feasible planning route wins cost-first, while remaining
        # explicitly provisional rather than quality-certified.
        self.assertEqual(strategies['cost_first']['steps'][0]['model_id'],'deepseek-flash')
        self.assertEqual(strategies['cost_first']['quality_evidence_status'],'incomplete')
        self.assertEqual(strategies['quality_first']['steps'][0]['model_id'],'claude-opus-5-5')
        self.assertEqual(strategies['quality_first']['quality_evidence_status'],'configured')
        self.assertFalse(strategies['quality_first']['runnable'])
        self.assertTrue(all(not row['runnable'] for row in out['routes']))
        self.assertIn('proxy',out['token_prediction_basis'])
        self.assertEqual(strategies['quality_first']['comparison_method'],
                         'normalized_step_evidence_then_objective_no_fixed_split_bias')
        # The originalLY DAG and its T2 dependency remain available for
        # research even when Direct is the preferred topology.
        self.assertEqual(out['task_plan']['subtasks'][1]['depends_on'], ['T1'])
        self.assertEqual(out['candidate_model_evidence_by_plan_type']['split']['T2'][0]['input_tokens_est'],300)

    def test_budget_rejects_out_of_range_allocations(self):
        out=build_planning_routes(request(budget=0.00001),plan(),predictions(),self.pool,
                                  baseline_model_id='qwen3-8b')
        self.assertEqual(out['status'],'infeasible')
        self.assertTrue(all(r['route'] is None for r in out['recommendations']))

    def test_missing_llc_token_rows_fail_closed(self):
        p=predictions();p['predictions'].pop()
        with self.assertRaises(ContractError) as raised:
            build_planning_routes(request(),plan(),p,self.pool,baseline_model_id='qwen3-8b')
        self.assertEqual(raised.exception.code,'PREDICTION_COVERAGE_MISSING')

    def test_quality_unknown_not_treated_as_certified(self):
        p=plan()
        for t in p['subtasks']: t['dimensions']=['multilingual']
        out=build_planning_routes(request(),p,predictions(),self.pool,baseline_model_id='qwen3-8b')
        for group in out['recommendations']:
            route=group['route']
            if route and route['plan_type']=='split':
                self.assertEqual(route['quality_evidence_status'],'incomplete')
                self.assertIsNone(route['estimated_quality'])

    def test_does_not_override_existing_ly_taskplan(self):
        initial=plan(); copied=deepcopy(initial)
        build_planning_routes(request(),initial,predictions(),self.pool,baseline_model_id='qwen3-8b')
        self.assertEqual(initial,copied)

    def test_preview_uses_plan_only_without_calling_adapter(self):
        class Adapter:
            def call_llm(self,**kwargs):
                raise AssertionError('must not call provider')
        models=[dict(model_id='qwen3-8b',provider='course_mock',callable=True,
                     input_modalities=['text'],context_window_tokens=8192,supports_tools=False,
                     pricing=dict(input_usd_per_1m=0,output_usd_per_1m=0),
                     quality_scores={},quality_source=None,price_date='2026-11-23')]
        calls={'predictions':0}
        def predict(_plan, _candidates, _generation):
            calls['predictions']+=1
            return predictions()
        service=RunService(analyze=lambda _: plan(),filter_candidates=lambda _: (_ for _ in ()).throw(AssertionError('YJR callable filter must not run')),
                           predict_tokens=predict,models=models,adapter=Adapter(),build_messages=lambda x:x,
                           count_input_tokens=lambda *x:0,policy=CostPolicy(allow_unknown_quality=True))
        service.reference_model_pool=self.pool
        service.planning_only=True
        service.planning_baseline_model_id='qwen3-8b'
        result=service.preview_routes(request())
        self.assertTrue(result['planning_only'])
        self.assertEqual(calls['predictions'],1)
        self.assertEqual(service.run(request())['error']['code'],'PLANNING_ONLY_NO_EXECUTION')


    def test_planning_endpoint_refuses_execution_without_calling_provider(self):
        from types import SimpleNamespace
        from fastapi.testclient import TestClient
        from syh.app.api import create_app
        service=SimpleNamespace(planning_only=True,
                                run=lambda *_: (_ for _ in ()).throw(AssertionError('never execute')))
        with TestClient(create_app(service=service)) as client:
            response=client.post('/api/v1/run',json=request())
        self.assertEqual(response.status_code,409)
        self.assertEqual(response.json()['error']['code'],'PLANNING_ONLY_NO_EXECUTION')


class ReclassificationTests(unittest.TestCase):
    def test_real_per_task_ly_output_is_preserved(self):
        class LY:
            def analyze(self,req):
                self_request=req['original_prompt']
                labels=['reasoning'] if 'T1' in self_request else ['knowledge']
                return {'direct_task':{'dimensions':labels,
                          'dimension_confidence':{labels[0]:.9}}}
        revised,info=enrich_subtask_dimensions(request(),plan(),LY())
        self.assertEqual(revised['subtasks'][0]['dimensions'],['reasoning'])
        self.assertEqual(revised['subtasks'][1]['dimensions'],['knowledge'])
        self.assertEqual(info['classified_subtasks'],['T1','T2'])
        self.assertEqual(revised['subtasks'][1]['depends_on'],['T1'])

if __name__=='__main__':unittest.main()
