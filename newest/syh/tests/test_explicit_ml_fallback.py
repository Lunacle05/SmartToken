"""Regression for actual Chinese task and preview/execute decision consistency."""
import unittest
from copy import deepcopy
from syh.src.contracts import validate_inputs
from syh.src.planning_policy import explicit_workflow_parts, upgrade_explicit_direct
from syh.src.optimizer.routes import rank_routes
from syh.src.optimizer.plan_selector import choose_execution_plan
from syh.src.optimizer.solver import assign_models
from syh.src.optimizer.costs import CostPolicy

PROMPT = '先整理订单数据，再分别计算各类商品的增长率、分析用户反馈，最后综合这些结果生成报告。'


class ExplicitFallbackTest(unittest.TestCase):
    def setUp(self):
        self.request = dict(schema_version='1.0', request_id='test-order-20261123', original_prompt=PROMPT,
                            constraints=dict(budget_usd=.05, quality_priority='balanced', max_subtasks=4, allow_split=True),
                            generation=dict(temperature=0.2, max_output_tokens=128))
        self.plan = dict(schema_version='1.0', request_id=self.request['request_id'], subtasks=[],
                         direct_task=dict(subtask_id='DIRECT', instruction=PROMPT, dimensions=[],
                                          dimension_confidence={}, depends_on=[], input_refs=['original_prompt'], output_type='text'))
        self.models = [dict(model_id='qwen3-8b', provider='course_mock', callable=True,
                            input_modalities=['text'], context_window_tokens=8192,
                            supports_tools=False, pricing=dict(input_usd_per_1m=0, output_usd_per_1m=0),
                            quality_scores={}, quality_source=None, price_date='2026-11-23')]
        self.policy = CostPolicy(allow_unknown_quality=True)

    def build(self, request=None):
        request = request or self.request
        plan, trace = upgrade_explicit_direct(request, deepcopy(self.plan))
        eligible = {step['subtask_id']: ['qwen3-8b'] for step in [plan['direct_task'], *plan['subtasks']]}
        candidates = dict(schema_version='1.0', request_id=request['request_id'], eligible_models=eligible)
        predictions = dict(schema_version='1.0', request_id=request['request_id'], predictor_version='dl-fixture', predictions=[
            dict(subtask_id=sid, model_id='qwen3-8b', input_tokens_est=20, output_tokens_est=40) for sid in eligible])
        validate_inputs(request, plan, candidates, predictions, self.models)
        return plan, trace, candidates, predictions

    def test_user_exact_prompt_branches_and_joins(self):
        plan, trace, _, _ = self.build()
        self.assertTrue(trace['rule_fallback_applied'])
        self.assertEqual(trace['source'], 'ml_first_explicit_rule_fallback')
        self.assertEqual([t['subtask_id'] for t in plan['subtasks']], ['T1','T2','T3','T4'])
        self.assertEqual([t['depends_on'] for t in plan['subtasks']], [[],['T1'],['T1'],['T2','T3']])
        self.assertEqual(plan['subtasks'][3]['input_refs'], ['original_prompt','T2.output','T3.output'])
        self.assertTrue(all(not t['dimensions'] for t in plan['subtasks']), 'rule must not forge ML predictions')

    def test_no_split_for_ordinary_chat_or_disabled(self):
        self.assertIsNone(explicit_workflow_parts('我想吃三种口味的冰淇淋'))
        request = deepcopy(self.request)
        request['constraints']['allow_split'] = False
        plan, trace = upgrade_explicit_direct(request,self.plan)
        self.assertEqual(plan['subtasks'],[])
        self.assertFalse(trace['rule_fallback_applied'])
        request = deepcopy(self.request)
        request['constraints']['max_subtasks'] = 3
        plan, trace = upgrade_explicit_direct(request,self.plan)
        self.assertEqual(plan['subtasks'],[])

    def test_existing_ml_split_preserved(self):
        original,_ ,_,_ = self.build()
        result, trace = upgrade_explicit_direct(self.request, original)
        self.assertIs(result,original)
        self.assertFalse(trace['rule_fallback_applied'])

    def test_preview_and_execution_selection_agree_on_zero_cost(self):
        plan, _, candidates, predictions = self.build()
        for preference, expected in [('cost_first','direct'),('balanced','split'),('quality_first','split')]:
            request = deepcopy(self.request)
            request['constraints']['quality_priority'] = preference
            view = rank_routes(request, plan, candidates, predictions, self.models, policy=self.policy)
            self.assertEqual(view['task_plan']['subtasks'][3]['depends_on'], ['T2','T3'])
            by_pref = {r['preference']:r['route'] for r in view['recommendations']}
            self.assertEqual(by_pref[preference]['plan_type'],expected, preference)
            self.assertEqual(view['routes'][0]['plan_type'],expected, preference)
            allocations=assign_models(plan, candidates, predictions, request['constraints'], self.models,
                                      request=request, policy=self.policy)
            decision = choose_execution_plan(request, allocations, task_plan=plan)
            self.assertEqual(decision['selected_plan'],expected, preference)
            if expected=='split':
                self.assertEqual(len(decision['assignments']),4)
            self.assertIsNone(view['routes'][0]['estimated_quality'])


if __name__ == '__main__': unittest.main()
