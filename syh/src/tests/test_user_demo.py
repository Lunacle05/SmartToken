from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from syh.app.api import create_app
from syh.src.contracts import ContractError
from syh.src.demo_service import DemoService


class UserDemoTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.bundle=json.loads((Path(__file__).parents[1]/'data/offline/bundle.json').read_text(encoding='utf-8'))
        self.service=DemoService(self.bundle,Path(self.temp.name)/'demo.db')
        self.prompt='请用Python编写复利程序，再计算本金100、利率10%、2期后的金额。'
    def tearDown(self):self.temp.cleanup()

    def test_free_input_three_groups_three_paths_real_algorithm_no_network(self):
        with patch('socket.create_connection',side_effect=AssertionError('No network')):
            view=self.service.plan(dict(prompt=self.prompt))
        self.assertEqual([len(g['routes']) for g in view['recommendations']],[3,3,3])
        self.assertEqual(view['api_calls'],0)
        self.assertFalse(view['real_execution_available'])
        self.assertTrue(all(len({r['route_id'] for r in g['routes']})==3 for g in view['recommendations']))
        for group in view['recommendations']:
            for route in group['routes']:
                difference=view['baseline']['estimated_cost_usd']-route['estimated_total_cost_usd']
                self.assertAlmostEqual(route['comparison']['estimated_saving_usd'],difference)
                self.assertAlmostEqual(route['comparison']['estimated_saving_percent'],difference/view['baseline']['estimated_cost_usd']*100)

    def test_selected_alternative_is_the_executed_simulation_and_survives_restart(self):
        view=self.service.plan(dict(prompt=self.prompt));route=view['recommendations'][0]['routes'][2]
        body=dict(plan_id=view['plan_id'],route_id=route['route_id'])
        result=self.service.simulate(body)
        self.assertEqual([(x['subtask_id'],x['model_id']) for x in result['trace']],[(x['subtask_id'],x['model_id']) for x in route['steps']])
        self.assertIn('121.00',result['example_answer'])
        self.assertIsNone(result['actual_cost_usd']);self.assertIsNone(result['actual_quality'])
        self.assertFalse(result['real_execution']['enabled'])
        again=DemoService(self.bundle,Path(self.temp.name)/'demo.db').simulate(body)
        self.assertEqual(again,result)
        if len(result['trace'])>1:self.assertTrue(result['trace'][-1]['simulated_context'])

    def test_other_tasks_are_supported_and_assumptions_are_visible(self):
        view=self.service.plan(dict(prompt='请为我整理一份市场研究报告，并给出实施计划。'))
        self.assertTrue(view['unsupported_quality_dimensions'])
        result=self.service.simulate(dict(plan_id=view['plan_id'],route_id=view['recommendations'][0]['routes'][0]['route_id']))
        self.assertEqual(result['answer_source'],'illustrative_task_outline')
        self.assertIn('市场研究',result['example_answer'])
        self.assertFalse(result['quality_verified'])

    def test_budget_no_solution_and_invalid_selection_do_not_fake_routes(self):
        view=self.service.plan(dict(prompt=self.prompt,budget_usd=0))
        self.assertTrue(all(not g['routes'] for g in view['recommendations']))
        with self.assertRaises(ContractError):self.service.simulate(dict(plan_id=view['plan_id'],route_id='forged'))
        with self.assertRaises(ContractError):self.service.plan(dict(prompt='x',minimum_quality=1.1))

    def test_zero_baseline_does_not_invent_percentage(self):
        changed=deepcopy(self.bundle)
        for model in changed['models']:model['pricing']=dict(input_usd_per_1m=0,output_usd_per_1m=0)
        view=DemoService(changed,Path(self.temp.name)/'zero.db').plan(dict(prompt=self.prompt))
        self.assertTrue(all(r['comparison']['estimated_saving_percent'] is None for g in view['recommendations'] for r in g['routes']))
        json.dumps(view,allow_nan=False)

    def test_demo_http_and_real_execution_stays_unconfigured(self):
        client=TestClient(create_app(demo=self.service))
        response=client.post('/api/v1/demo/plan',json=dict(prompt=self.prompt));self.assertEqual(response.status_code,200)
        view=response.json();route=view['recommendations'][1]['routes'][1]
        result=client.post('/api/v1/demo/simulate',json=dict(plan_id=view['plan_id'],route_id=route['route_id']))
        self.assertEqual(result.status_code,200);self.assertEqual(result.json()['status'],'simulated')
        bad=client.post('/api/v1/demo/simulate',json=dict(plan_id=view['plan_id'],route_id='fake'))
        self.assertEqual(bad.status_code,422)
        self.assertEqual(client.post('/api/v1/run',json={}).status_code,422)


if __name__=='__main__':unittest.main()
