"""UI route projection must expose genuine LY dependencies, even if no model is feasible."""
from copy import deepcopy
import unittest

from syh.src.optimizer.costs import CostPolicy
from syh.src.optimizer.routes import rank_routes


class TaskPlanProjectionTest(unittest.TestCase):
    def setUp(self):
        rid = 'graph-demo-1'
        self.request = dict(schema_version='1.0', request_id=rid, original_prompt='分析销售额再分别画图和计算均值最后总结',
                            constraints=dict(budget_usd=.05, quality_priority='balanced', max_subtasks=4, allow_split=True),
                            generation=dict(temperature=.2, max_output_tokens=128))
        tasks = [
            dict(subtask_id='T1', instruction='整理数据', dimensions=['knowledge'], depends_on=[], input_refs=['original_prompt'], output_type='text'),
            dict(subtask_id='T2', instruction='绘制图表', dimensions=['coding'], depends_on=['T1'], input_refs=['T1.output'], output_type='text'),
            dict(subtask_id='T3', instruction='计算均值', dimensions=['math'], depends_on=['T1'], input_refs=['T1.output'], output_type='text'),
            dict(subtask_id='T4', instruction='合成报告', dimensions=['reasoning'], depends_on=['T2', 'T3'], input_refs=['T2.output', 'T3.output'], output_type='text'),
        ]
        direct = dict(subtask_id='DIRECT', instruction='直接分析全部问题', dimensions=[], depends_on=[], input_refs=['original_prompt'], output_type='text')
        self.plan = dict(schema_version='1.0', request_id=rid, subtasks=tasks, direct_task=direct)
        self.models = [dict(model_id=mid, provider='mock', callable=True, context_window_tokens=8192,
                            supports_tools=False, input_modalities=['text'], pricing=dict(input_usd_per_1m=.15, output_usd_per_1m=.4),
                            quality_scores={}, quality_source=None, price_date='2026-11-23') for mid in ['example-model-A', 'example-model-B']]
        self.candidates = dict(schema_version='1.0', request_id=rid,
                               eligible_models={t['subtask_id']:[m['model_id'] for m in self.models] for t in [direct, *tasks]})
        self.predictions = dict(schema_version='1.0', request_id=rid, predictor_version='llc-test', predictions=[
            dict(subtask_id=sid, model_id=mid, input_tokens_est=23+idx, output_tokens_est=40+idx)
            for idx, sid in enumerate(self.candidates['eligible_models']) for mid in self.candidates['eligible_models'][sid]])

    def preview(self, request=None):
        return rank_routes(request or self.request, self.plan, self.candidates, self.predictions, self.models,
                           policy=CostPolicy(allow_unknown_quality=True))

    def test_exposes_plan_and_per_task_predictions(self):
        result = self.preview()
        self.assertEqual(result['routing_view_version'], '1.0')
        self.assertEqual(result['task_plan']['request_id'], self.request['request_id'])
        self.assertEqual(result['task_plan']['subtasks'][3]['depends_on'], ['T2', 'T3'])
        self.assertEqual(result['task_plan']['subtasks'][2]['input_refs'], ['T1.output'])
        self.assertTrue(any(r['plan_type']=='split' for r in result['routes']))
        split = next(r for r in result['routes'] if r['plan_type']=='split')
        self.assertEqual(split['steps'][-1]['depends_on'], ['T2', 'T3'])
        self.assertIsInstance(split['steps'][2]['input_tokens_est'], int)
        self.assertTrue(split['steps'][2]['model_id'].startswith('example-model-'))
        self.assertEqual(len(result['recommendations']), 3)

    def test_plan_still_visible_if_budget_excludes_all_routes(self):
        request=deepcopy(self.request)
        request['constraints']['budget_usd']=0
        result=self.preview(request)
        self.assertEqual(result['routes'], [])
        self.assertEqual(result['status'], 'infeasible')
        self.assertEqual(result['task_plan']['subtasks'][3]['depends_on'], ['T2','T3'])


if __name__=='__main__':
    unittest.main()
