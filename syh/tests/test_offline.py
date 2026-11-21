from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.src.offline import OfflineRouting
from syh.tests.test_objectives import fixture


def bundle():
    r,p,models,c,pred,policy=fixture()
    for m in models:m.update(provider='offline_history_only',context_window_tokens=131072)
    return dict(offline_bundle_version='1.0',models=models,quality_source=policy.quality_source,
        minimum_quality=.5,pricing_basis='synthetic test scenario',context_basis='test ceiling',
        predictor_version='synthetic-test',input_estimator='synthetic-test',limitations=['synthetic unit test'],
        samples=[dict(sample_id='synthetic-history',dataset='synthetic-test',prompt=r['original_prompt'],dimensions=['math'],
            predictions=[x for x in pred['predictions'] if x['subtask_id']=='DIRECT'],
            outcomes={m['model_id']:dict(score=0,cost=.001,input_tokens=1000,output_tokens=0) for m in models})])


class OfflineTests(unittest.TestCase):
    def test_preferences_and_historical_outcomes_are_separate(self):
        data=bundle();router=OfflineRouting(data);r=fixture()[0]
        with patch('socket.create_connection',side_effect=AssertionError('No network permitted')):
            view=router.preview(r)
        self.assertEqual([x['route']['steps'][0]['model_id'] for x in view['recommendations']],['cheap','value','strong'])
        self.assertEqual(view['inference_api_calls'],0)
        self.assertFalse(view['execution_supported'])
        self.assertEqual(view['callable_model_count'],0)
        self.assertEqual(view['offline_model_count'],3)
        changed=deepcopy(data)
        for outcome in changed['samples'][0]['outcomes'].values():outcome.update(score=1,cost=999)
        other=OfflineRouting(changed).preview(r)
        self.assertEqual([x['route'] for x in view['recommendations']],[x['route'] for x in other['recommendations']])
        json.dumps(view,allow_nan=False)

    def test_offline_http_cannot_execute_and_unknown_prompts_rejected(self):
        client=TestClient(create_app(offline=OfflineRouting(bundle())))
        catalog=client.get('/api/v1/offline/catalog').json()
        self.assertFalse(catalog['execution_supported'])
        r=fixture()[0]
        self.assertEqual(client.post('/api/v1/offline/routes',json=r).status_code,200)
        r['original_prompt']='not an observed question'
        blocked=client.post('/api/v1/offline/routes',json=r)
        self.assertEqual(blocked.status_code,422)
        self.assertEqual(blocked.json()['error']['code'],'OFFLINE_SAMPLE_NOT_FOUND')
        self.assertEqual(client.post('/api/v1/run',json=r).status_code,503)

    def test_duplicate_recommendations_are_reported(self):
        data=bundle()
        for model in data['models']:
            model['quality_scores']['math']=.8;model['pricing']=dict(input_usd_per_1m=0,output_usd_per_1m=0)
        view=OfflineRouting(data).preview(fixture()[0])
        self.assertEqual([r['same_as'] for r in view['recommendations']],[None,'cost_first','cost_first'])
        self.assertIsNone(view['recommendations'][1]['route']['quality_per_usd'])
        json.dumps(view,allow_nan=False)

    def test_evaluation_reports_failures_and_original_bills_without_new_api_cost(self):
        report=OfflineRouting(bundle()).evaluate()
        self.assertEqual(report['inference_api_calls'],0)
        self.assertIsNone(report['split_end_to_end_quality'])
        self.assertEqual(report['aggregates']['balanced']['historical_score_mean'],0)
        self.assertEqual(report['aggregates']['balanced']['historical_cost_total_usd'],.001)


if __name__=='__main__':unittest.main()
