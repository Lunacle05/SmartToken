"""Recommendation-only contracts, using explicit synthetic upstream fixtures."""
from copy import deepcopy
import unittest
from syh.tests.test_token_objective import fixture
from syh.src.contracts import ContractError


class RecommendationTests(unittest.TestCase):
    def service(self, *, status='ok', models=None):
        from syh.src.recommendations import RecommendationService
        r,p,c,n,m=fixture()
        self.upstream_predictions=0
        def analyze(request):
            plan=deepcopy(p); plan['request_id']=request['request_id']
            return dict(plan=plan,audit=dict(status=status,llm_calls=[]))
        def predict(plan,candidates,generation):
            self.upstream_predictions+=1
            matrix=deepcopy(n);matrix['request_id']=plan['request_id']
            matrix['predictions']=[x for x in matrix['predictions']
                if x['model_id'] in candidates['eligible_models'].get(x['subtask_id'],[]) ]
            return matrix
        service=RecommendationService(analyze=analyze,predict_tokens=predict,
            models=models or m,minimum_quality=dict(math=.5),quality_source='synthetic-unit-test',
            evidence=dict(input_counting='synthetic fixture',pricing_basis='synthetic fixture'))
        return service,r

    def test_forecast_has_no_execution_or_observed_usage(self):
        service,request=self.service()
        original=deepcopy(request)
        view=service.recommend(request)
        self.assertEqual(view['data_mode'],'recommendation_forecast')
        self.assertFalse(view['execution_supported'])
        self.assertFalse(view['execution_performed'])
        self.assertIsNone(view['actual_total_tokens'])
        self.assertIsNone(view['realized_saving_rate'])
        self.assertIsNone(view['observed_quality'])
        self.assertEqual(view['callable_model_count'],0)
        self.assertEqual(view['reference_model_count'],2)
        self.assertFalse(hasattr(service,'run'))
        self.assertFalse(hasattr(service,'adapter'))
        self.assertEqual(request,original)
        self.assertEqual(view['recommended_route']['estimated_total_tokens'],20)
        self.assertEqual(view['uncertainty']['calibration_status'],'not_calibrated_for_this_request')
        self.assertIsNone(view['uncertainty']['prediction_interval'])

    def test_unreviewed_plan_has_only_a_direct_reference_prediction(self):
        service,request=self.service(status='needs_review')
        view=service.recommend(request)
        self.assertEqual(view['status'],'needs_review')
        self.assertEqual(view['routes'],[])
        self.assertEqual(self.upstream_predictions,1)
        self.assertEqual(len(view['forecast']['rows']),2)
        self.assertEqual(view['forecast']['plan_basis'],'direct_reference_pending_review')

    def test_missing_quality_is_not_replaced_with_a_pass(self):
        models=fixture()[-1]
        for model in models:model['quality_scores']={}
        service,request=self.service(models=models)
        view=service.recommend(request)
        self.assertEqual(view['status'],'infeasible')
        self.assertEqual(view['routes'],[])
        self.assertTrue(view['candidate_rejections'])

    def test_unread_attachment_without_contents_is_rejected(self):
        service,request=self.service()
        request['attachments']=[dict(name='unread.png')]
        with self.assertRaises(ContractError) as ctx:service.recommend(request)
        self.assertEqual(ctx.exception.code,'MATERIAL_INVALID')
        self.assertEqual(self.upstream_predictions,0)

    def test_llm_planning_receipt_cannot_claim_zero_calls(self):
        service,request=self.service()
        p=fixture()[1]
        service.analyze=lambda _:dict(plan=p,audit=dict(status='ok',llm_calls=[dict(model='unexpected')]))
        with self.assertRaises(ContractError):service.recommend(request)

    def test_output_cap_risk_is_visible_not_a_quality_guarantee(self):
        service,request=self.service()
        request['generation']['max_output_tokens']=5
        view=service.recommend(request)
        self.assertEqual(view['status'],'needs_review')
        self.assertIn('OUTPUT_CAP_BELOW_FORECAST',view['risk_codes'])
        self.assertFalse(view['recommended_route']['answer_quality_verified'])

    def test_unknown_objective_is_rejected(self):
        from syh.src.optimizer.costs import CostPolicy,validate_policy
        with self.assertRaises(ContractError):
            validate_policy(CostPolicy(objective='invented'),fixture()[-1])

    def test_output_cap_warning_covers_other_preference_cards(self):
        models=fixture()[-1]
        models[0]['quality_scores']['math']=.95
        models[1]['quality_scores']['math']=.5
        service,request=self.service(models=models)
        request['generation']['max_output_tokens']=50
        view=service.recommend(request)
        quality=next(r['route'] for r in view['recommendations'] if r['preference']=='quality_first')
        self.assertTrue(quality['output_cap_risk'])
        self.assertFalse(quality['execution_available'])

    def test_http_recommendation_endpoint_and_execution_disabled(self):
        from fastapi.testclient import TestClient
        from syh.app.api import create_app
        service,request=self.service()
        client=TestClient(create_app(recommender=service,execution_enabled=False))
        response=client.post('/api/v1/recommendations',json=request)
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.json()['execution_performed'])
        self.assertEqual(client.post('/api/v1/run',json=request).status_code,405)
        self.assertEqual(client.post('/api/v1/recommendations',json={}).status_code,422)
        self.assertEqual(TestClient(create_app()).post('/api/v1/recommendations',json=request).status_code,503)


if __name__=='__main__':
    unittest.main()
