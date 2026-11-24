"""Quality/plan abstention must not erase independently labelled DL forecasts."""
import base64
from copy import deepcopy
import unittest
from unittest.mock import patch
from syh.src.contracts import ContractError
from syh.src.recommendations import RecommendationService
from syh.tests.test_token_objective import fixture


class ReferenceForecastTests(unittest.TestCase):
    def service(self, *, status='ok', has_plan=True, dimensions=None):
        request, plan, _, _, models = fixture()
        request['original_prompt'] = '写一个300字的白夜行读后感'
        plan['subtasks'] = []
        plan['direct_task'].update(instruction=request['original_prompt'],
                                  dimensions=dimensions or ['instruction_following'])
        self.calls = []
        def analyze(req):
            p = deepcopy(plan); p['request_id'] = req['request_id']
            return dict(plan=p if has_plan else None, audit=dict(status=status,
                reasons=['uncertain_labels'] if status!='ok' else [], llm_calls=[]))
        def predict(p, candidates, generation):
            self.calls.append((deepcopy(p),deepcopy(candidates)))
            return dict(schema_version='1.0', request_id=p['request_id'], predictor_version='test-predictor',
                predictions=[dict(subtask_id=sid,model_id=mid,input_tokens_est=30,
                    output_tokens_est=70 if mid=='cheap-long' else 170,
                    raw_output_tokens_est=70 if mid=='cheap-long' else 170)
                    for sid,mids in candidates['eligible_models'].items() for mid in mids])
        return RecommendationService(analyze=analyze,predict_tokens=predict,models=models,
            minimum_quality={'math':.5},quality_source='synthetic-unit-test',evidence={}), request

    def test_book_review_missing_quality_still_has_actual_callback_forecasts(self):
        service, request = self.service()
        view = service.recommend(request)
        self.assertEqual(view['status'],'infeasible')
        self.assertEqual(view['routes'],[])
        forecast = view['forecast']
        self.assertEqual(forecast['status'],'ready')
        self.assertEqual([r['estimated_total_tokens'] for r in forecast['rows']],[100,200])
        self.assertEqual(len(self.calls),1,'One DL call covers all direct reference IDs')
        self.assertFalse(forecast['quality_guaranteed'])
        self.assertTrue(all(not r['strict_quality_eligible'] for r in forecast['rows']))
        self.assertIsNone(view['actual_total_tokens'])
        self.assertFalse(view['execution_performed'])

    def test_uncertain_plan_keeps_audit_and_uses_literal_direct_reference(self):
        service, request = self.service(status='needs_review',has_plan=False)
        view = service.recommend(request)
        self.assertEqual(view['status'],'needs_review')
        self.assertEqual(view['planning_audit']['reasons'],['uncertain_labels'])
        self.assertEqual(view['routes'],[])
        self.assertEqual(view['forecast']['plan_basis'],'direct_reference_pending_review')
        self.assertEqual(view['forecast']['status'],'partial')
        p=self.calls[0][0]
        self.assertEqual(p['direct_task']['instruction'],request['original_prompt'])
        self.assertEqual(p['direct_task']['dimensions'],[])
        self.assertEqual(p['subtasks'],[])
        self.assertEqual(len(view['forecast']['rows']),2)

    def test_material_review_preserves_actual_text_forecast_without_strict_routes(self):
        service,request=self.service()
        request['original_prompt']='帮我完成一下这个作业'
        request['attachments']=[dict(name='assignment.pdf',content_base64='cGRm')]
        extracted=dict(context_text='actual OCR assignment text',sources=[dict(name='assignment.pdf',text_chars=26)],
            warnings=['OCR_TEXT_UNVERIFIED'],requires_review=True,extracted_text_chars=26)
        with patch('syh.src.materials.extract_materials',return_value=extracted):
            view=service.recommend(request)
        self.assertEqual(view['forecast']['status'],'partial')
        self.assertEqual(view['routes'],[])
        self.assertEqual(self.calls[0][0]['_material_context'],'actual OCR assignment text')
        self.assertEqual(self.calls[0][0]['direct_task']['instruction'],request['original_prompt'])
        self.assertEqual(view['forecast']['scope'],'prompt_and_extracted_materials')
        self.assertEqual(view['materials']['extracted_text_chars'],26)

    def test_output_limit_and_budget_flag_estimates_without_clipping(self):
        service,request=self.service()
        request['generation']['max_output_tokens']=5
        request['constraints']['budget_usd']=0
        view=service.recommend(request)
        row=view['forecast']['rows'][0]
        self.assertEqual(row['output_tokens_est'],70)
        self.assertTrue(row['output_cap_risk'])
        self.assertFalse(row['within_budget'])
        self.assertTrue(row['within_context_window'])

    def test_model_without_quality_does_not_replace_known_bad_quality(self):
        service,request=self.service(dimensions=['math'])
        service.models[0]['quality_scores']['math']=.1
        view=service.recommend(request)
        rows={r['model_id']:r for r in view['forecast']['rows']}
        self.assertFalse(rows['cheap-long']['strict_quality_eligible'])
        self.assertTrue(rows['costly-short']['strict_quality_eligible'])
        self.assertEqual(view['recommended_route']['steps'][0]['model_id'],'costly-short')

    def test_reference_context_check_reserves_requested_output_like_strict_solver(self):
        service,request=self.service(dimensions=['math'])
        request['generation']['max_output_tokens']=20_000
        view=service.recommend(request)
        self.assertEqual(view['routes'],[])
        self.assertTrue(all(not r['within_context_window'] for r in view['forecast']['rows']))
        self.assertEqual(view['forecast']['rows'][0]['context_tokens_reserved'],20_030)

    def test_invalid_supplied_file_stops_before_any_prediction(self):
        service,request=self.service()
        request['attachments']=[dict(name='bad.pdf',content_base64=base64.b64encode(b'not a PDF').decode())]
        with self.assertRaises(ContractError):service.recommend(request)
        self.assertEqual(self.calls,[])

    def test_malformed_prediction_is_not_replaced_by_zero(self):
        service,request=self.service()
        service.predict_tokens=lambda *args:dict(schema_version='1.0',request_id=request['request_id'],predictor_version='broken',predictions=[])
        with self.assertRaises(ContractError):service.recommend(request)


if __name__=='__main__':unittest.main()
