"""Budget-checked Top 3 for both topologies, not only the recommended route."""
import unittest
from syh.tests.test_strategy_routing_v582 import compute, pool


class StructurePreviewV583(unittest.TestCase):
    def test_each_preference_has_independent_structural_shortlists(self):
        output = compute()
        matrix = output['candidate_top3_by_preference_and_topology']
        for pref in ('cost_first', 'balanced', 'quality_first'):
            comp = output['topology_comparison_by_preference'][pref]
            for kind in ('direct', 'split'):
                entry = comp['structures'][kind]
                self.assertEqual(entry['status'], 'feasible')
                route = entry['route']
                self.assertIsNotNone(route['ranking_evidence'])
                candidates = matrix[pref][kind]
                self.assertTrue(candidates['budget_verified'])
                self.assertEqual(candidates['plan_type'], kind)
                self.assertEqual(set(candidates['candidates_by_task']),
                                 {s['subtask_id'] for s in route['steps']})
                for s in route['steps']:
                    rows = candidates['candidates_by_task'][s['subtask_id']]
                    self.assertTrue(1 <= len(rows) <= 3)
                    self.assertEqual(rows[0]['model_id'], s['model_id'])
                    self.assertTrue(all(r['planning_status'] != 'excluded' for r in rows))
            winner = comp['selected_plan_type']
            self.assertEqual(output['candidate_top3_by_preference'][pref]['candidates_by_task'],
                             matrix[pref][winner]['candidates_by_task'])

    def test_never_claim_complete_quality_when_unknown(self):
        models=[dict(m, quality_evidence_verified=False,
                     quality_scores={'reasoning':None,'knowledge':None}) for m in pool()]
        output=compute(models)
        for pref in ('cost_first','balanced','quality_first'):
            for entry in output['topology_comparison_by_preference'][pref]['structures'].values():
                if entry['status']=='feasible':
                    self.assertIsNone(entry['ranking_evidence']['quality_metric_value'])
                    self.assertTrue(entry['route']['planning_only'])
                    self.assertFalse(entry['route']['runnable'])

if __name__=='__main__':
    unittest.main()
