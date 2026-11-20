from copy import deepcopy
import unittest
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.src.contracts import ContractError
from syh.src.mocks import load, mock_service
from syh.src.optimizer.costs import ExtraCall
from syh.src.optimizer.solver import assign_models
from yjr.src.model_catalog.catalog import Catalog


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.service, self.request = mock_service(), load('01_')

    def test_three_distinct_routes_and_labels_no_execution_or_run_claim(self):
        view = self.service.preview_routes(self.request)
        self.assertEqual(len(view['routes']), 3)
        self.assertEqual([r['rank'] for r in view['routes']], [1, 2, 3])
        prices = [r['estimated_total_cost_usd'] for r in view['routes']]
        self.assertEqual(prices, sorted(prices))
        identities = [(r['plan_type'], tuple((s['subtask_id'], s['model_id']) for s in r['steps'])) for r in view['routes']]
        self.assertEqual(len(identities), len(set(identities)))
        step = view['routes'][0]['steps'][0]
        self.assertTrue(step['function'])
        self.assertTrue(step['dimensions'])
        self.assertEqual(self.service.adapter.calls, [])
        # Preview does not consume run IDs, and the real default optimizer agrees.
        result = self.service.run(self.request)
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(self.service.last_decision['estimated_total_cost_usd'], prices[0])

    def test_single_model_zero_price_only_two_paths_direct_first(self):
        model = deepcopy(self.service.models[0])
        model['pricing'] = dict(input_usd_per_1m=0, output_usd_per_1m=0)
        self.service.models = [model]
        self.service.filter_candidates = lambda p: dict(schema_version='1.0', request_id=p['request_id'],
            eligible_models={t['subtask_id']:[model['model_id']] for t in [p['direct_task']]+p['subtasks']})
        self.service.predict_tokens = lambda p,c,g: dict(schema_version='1.0', request_id=p['request_id'],
            predictor_version='synthetic', predictions=[dict(subtask_id=sid, model_id=mid,
                input_tokens_est=10, output_tokens_est=10) for sid,mids in c['eligible_models'].items() for mid in mids])
        view = self.service.preview_routes(self.request)
        self.assertEqual([r['plan_type'] for r in view['routes']], ['direct', 'split'])
        self.assertEqual(view['missing_routes'], 1)
        self.assertTrue(all(r['estimated_total_cost_usd']==0 for r in view['routes']))

    def test_unknown_quality_not_bypassed(self):
        self.service.policy.allow_unknown_quality = False
        view = self.service.preview_routes(self.request)
        self.assertEqual(view['status'], 'infeasible')
        self.assertEqual(view['routes'], [])
        self.assertEqual(self.service.adapter.calls, [])

    def test_upstream_candidate_rejections_reach_user_view(self):
        self.service.policy.allow_unknown_quality = False
        catalog = Catalog(self.service.models)
        self.service.filter_candidates = catalog.filter_candidates
        self.service.predict_tokens = lambda p,c,g: dict(schema_version='1.0',request_id=p['request_id'],
            predictor_version='empty-filtered',predictions=[])
        view = self.service.preview_routes(self.request)
        self.assertEqual(view['routes'], [])
        self.assertTrue(view['candidate_rejections'])
        self.assertTrue(all(r['reason_code']=='QUALITY_UNKNOWN' for r in view['candidate_rejections']))

    def test_billed_planner_disabled_before_analysis(self):
        self.service.policy.planner = ExtraCall(self.service.models[0]['model_id'], 1, 1)
        self.service.analyze = lambda _: self.fail('planner should not be called')
        with self.assertRaises(ContractError) as ctx:
            self.service.preview_routes(self.request)
        self.assertEqual(ctx.exception.code, 'PREVIEW_REQUIRES_LOCAL_PLANNER')

    def test_api_validation_errors_and_review_gate(self):
        client = TestClient(create_app(self.service))
        self.assertEqual(client.post('/api/v1/routes', json={}).status_code, 422)
        self.assertEqual(TestClient(create_app()).post('/api/v1/routes', json=self.request).status_code, 503)
        def review(_):
            raise ContractError('ML plan needs review', 'REVIEW_REQUIRED')
        self.service.analyze = review
        response = client.post('/api/v1/routes', json=self.request)
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['error']['code'], 'REVIEW_REQUIRED')
        self.assertEqual(self.service.adapter.calls, [])

    def test_no_split_budget_and_retry_overhead(self):
        self.request['constraints']['allow_split'] = False
        self.service.policy.max_retries = 2
        view = self.service.preview_routes(self.request)
        self.assertEqual(len(view['routes']), 1)  # DIRECT has one upstream candidate
        self.assertEqual(view['routes'][0]['plan_type'], 'direct')
        total = view['routes'][0]['estimated_total_cost_usd']
        base = view['routes'][0]['steps'][0]['base_task_cost_est_usd']
        self.assertAlmostEqual(total, base*3)
        self.request['constraints']['budget_usd'] = 0
        self.assertEqual(self.service.preview_routes(self.request)['routes'], [])

    def test_equal_price_large_pool_top_three_is_stable_and_bounded(self):
        request, plan, candidates, predictions = [load(s) for s in ('01_', '02_', '04_', '05_')]
        template = self.service.models[0]
        models = [dict(deepcopy(template), model_id=f'm-{i:02d}',
                       pricing=dict(input_usd_per_1m=0, output_usd_per_1m=0)) for i in range(20)]
        task = plan['subtasks'][0]
        plan['subtasks'] = [dict(deepcopy(task), subtask_id=f'T{i+1}', depends_on=[], input_refs=['original_prompt']) for i in range(4)]
        candidates['eligible_models'] = {sid:[m['model_id'] for m in reversed(models)] for sid in ['DIRECT','T1','T2','T3','T4']}
        predictions['predictions'] = [dict(subtask_id=sid,model_id=mid,input_tokens_est=10,output_tokens_est=10)
            for sid,mids in candidates['eligible_models'].items() for mid in mids]
        for context in (True, False):
            self.service.policy.input_includes_context = context
            stats = {}
            rows = assign_models(plan,candidates,predictions,request['constraints'],models,
                                 request=request,policy=self.service.policy,top_k=3,diagnostics=stats)
            keys = [r['key'][1] for r in rows[1]['ranked']]
            self.assertEqual(keys, [('m-00','m-00','m-00',f'm-{i:02d}') for i in range(3)])
            self.assertLess(stats['split']['visited_nodes'], 250)


if __name__ == '__main__':
    unittest.main()
