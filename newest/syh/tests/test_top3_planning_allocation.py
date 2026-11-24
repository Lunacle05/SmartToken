"""The UI shortlist is evidence-aware, budget-aware and tied to the chosen route."""
import unittest
from decimal import Decimal
from pathlib import Path
from syh.tests.test_planning_only_routing import request, plan, predictions
from syh.src.reference_model_pool import load_reference_model_pool
from syh.src.planning_allocator import build_planning_routes

ROOT = Path(__file__).resolve().parents[2]

class TopThreePlanningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pool = load_reference_model_pool(ROOT / 'yjr/configs/models.json')

    def test_preference_shortlists_have_selected_plus_two_budget_feasible(self):
        p = plan()
        p['direct_task']['dimensions'] = ['math','reasoning']
        p['subtasks'][0]['dimensions'] = ['math']
        p['subtasks'][1]['dimensions'] = ['reasoning']
        budget=.05
        out=build_planning_routes(request(budget=budget),p,predictions(),self.pool,
                                  baseline_model_id='qwen3-8b')
        self.assertEqual(len(out['candidate_top3_by_preference']), 3)
        for preference in ('cost_first','balanced','quality_first'):
            group = next(r for r in out['recommendations'] if r['preference'] == preference)
            route = group['route'];self.assertIsNotNone(route)
            chosen = out['candidate_top3_by_preference'][preference]
            self.assertEqual(chosen['plan_type'], route['plan_type'])
            self.assertEqual(set(chosen['candidates_by_task']),{s['subtask_id'] for s in route['steps']})
            step_by_id={s['subtask_id']:s for s in route['steps']}
            for task_id, rows in chosen['candidates_by_task'].items():
                self.assertLessEqual(len(rows),3)
                self.assertGreater(len(rows),0)
                self.assertEqual(rows[0]['model_id'],step_by_id[task_id]['model_id'])
                self.assertTrue(rows[0]['is_selected'])
                self.assertTrue(all(x['planning_status'] != 'excluded' for x in rows))
                self.assertEqual(len({x['model_id'] for x in rows}),len(rows))
                selected_cost=Decimal(str(rows[0]['estimated_cost_usd']))
                total=Decimal(str(route['estimated_total_cost_usd']))
                for candidate in rows:
                    self.assertLessEqual(total-selected_cost + Decimal(str(candidate['estimated_cost_usd'])),Decimal(str(budget))+Decimal('.000000001'))
                    self.assertEqual(candidate['rank_preference'],preference)
            self.assertEqual(len(out['candidate_model_evidence_by_plan_type'][route['plan_type']][next(iter(step_by_id))]),7)

    def test_quality_research_can_compare_math_without_falsely_qualifying(self):
        p=plan()
        p['direct_task']['dimensions']=['math']
        p['subtasks'][0]['dimensions']=['math']
        p['subtasks'][1]['dimensions']=['math']
        out=build_planning_routes(request(budget=.05),p,predictions(),self.pool,
                                  baseline_model_id='qwen3-8b')
        math_rows=out['candidate_model_evidence_by_plan_type']['direct']['DIRECT']
        opus=next(row for row in math_rows if row['model_id']=='claude-opus-5-5')
        flash=next(row for row in math_rows if row['model_id']=='deepseek-flash')
        self.assertEqual(opus['independent_benchmark_scores']['math'],97.1)
        self.assertTrue(opus['independent_benchmark_complete'])
        self.assertEqual(opus['planning_status'],'provisional')
        self.assertIsNone(opus['known_comparable_historical_scores'].get('math'))
        self.assertIsNone(flash['independent_benchmark_mean'])
        self.assertTrue(all(r['route']['quality_evidence_status']=='incomplete'
                            for r in out['recommendations'] if r['route']))


if __name__ == '__main__':unittest.main()
