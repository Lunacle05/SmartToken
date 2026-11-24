"""Audit both topology candidates without manufacturing a different winner."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
import unittest

from syh.src.planning_allocator import build_planning_routes
from syh.src.reference_model_pool import load_reference_model_pool
from syh.tests.test_planning_only_routing import request, plan, predictions

ROOT=Path(__file__).resolve().parents[2]


class DirectSplitComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool=load_reference_model_pool(ROOT/'yjr/configs/models.json')

    def build(self, req=None, task_plan=None, basis=None):
        return build_planning_routes(req or request(), task_plan or plan(),
                                     basis or predictions(), self.pool,
                                     baseline_model_id='qwen3-8b')

    def test_every_preference_preserves_both_feasible_structures(self):
        response=self.build()
        self.assertEqual(len(response['routes']), len({(r['plan_type'],tuple(s['model_id'] for s in r['steps'])) for r in response['routes']}))
        for preference in ('cost_first','balanced','quality_first'):
            structures=response['topology_comparison_by_preference'][preference]['structures']
            self.assertEqual(set(structures),{'direct','split'})
            self.assertTrue(all(v['status']=='feasible' for v in structures.values()))
            self.assertTrue(all(v['route'] and v['budget_feasible_allocations'] > 0 for v in structures.values()))
            self.assertEqual(sum(v['is_selected'] for v in structures.values()),1)
            recommendation=next(r for r in response['recommendations'] if r['preference']==preference)
            selected=structures[recommendation['route']['plan_type']]
            self.assertTrue(selected['is_selected'])
            self.assertEqual(selected['route']['steps'],recommendation['route']['steps'])
            self.assertIn('当前策略',response['topology_comparison_by_preference'][preference]['selection_explanation'])
            self.assertLessEqual(len(response['candidate_top3_by_preference'][preference]['candidates_by_task']),4)

    def test_split_disabled_is_explicit_not_hidden(self):
        req=request();req['constraints']['allow_split']=False
        response=self.build(req=req)
        for report in response['topology_comparison_by_preference'].values():
            split=report['structures']['split']
            self.assertEqual(split['reason_code'],'SPLIT_DISABLED')
            self.assertEqual(split['status'],'unavailable')
            self.assertIsNone(split['route'])

    def test_ly_not_splitting_is_explicit(self):
        task_plan=plan();task_plan['subtasks']=[]
        basis=predictions();basis['predictions']=[r for r in basis['predictions'] if r['subtask_id']=='DIRECT']
        response=self.build(task_plan=task_plan,basis=basis)
        self.assertEqual(response['topology_comparison_by_preference']['balanced']['structures']['split']['reason_code'],'SPLIT_NOT_GENERATED')

    def test_split_minimum_cost_too_high_is_explained(self):
        req=request(budget=.0002)
        response=self.build(req=req)
        split=response['topology_comparison_by_preference']['balanced']['structures']['split']
        self.assertEqual(split['reason_code'],'BUDGET_EXCEEDED')
        self.assertGreater(split['minimum_estimated_cost_usd'],req['constraints']['budget_usd'])
        self.assertIsNone(split['route'])

    def test_comparison_is_provenance_only_not_executing(self):
        response=self.build()
        self.assertTrue(response['planning_only'])
        self.assertFalse(response['execution_available'])
        self.assertIn('candidate_model_evidence_by_plan_type',response)
        self.assertNotIn('run_results',response)


if __name__=='__main__':
    unittest.main()
