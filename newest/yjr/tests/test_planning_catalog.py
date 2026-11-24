"""Separate catalogue-wide planning eligibility from API callability."""
import unittest
from yjr.src.model_catalog.planning_catalog import assess_planning_candidate

BASE=dict(model_id='model-A',input_modalities=['text'],context_window_tokens=4096,
          supports_tools=False,callable=False,quality_evidence_verified=True,
          quality_scores={'reasoning':70},minimum_quality={'reasoning':50})


class PlanningCatalogTests(unittest.TestCase):
    def test_uncallable_but_verified_model_is_valid_for_planning(self):
        row=assess_planning_candidate({'dimensions':['reasoning']},BASE,100,200,500)
        self.assertEqual(row['status'],'qualified')
        self.assertFalse(row['callable'])
        self.assertEqual(row['quality_score'],70)

    def test_unknown_quality_never_passes_certified_gate(self):
        row=assess_planning_candidate({'dimensions':['knowledge']},BASE,100,200,500)
        self.assertEqual(row['status'],'provisional')
        self.assertEqual(row['missing_dimensions'],['knowledge'])
        self.assertIsNone(row['quality_score'])

    def test_unverified_observation_not_used_to_exclude(self):
        model={**BASE,'quality_evidence_verified':False,'quality_scores':{'reasoning':2}}
        row=assess_planning_candidate({'dimensions':['reasoning']},model,100,200,500)
        self.assertEqual(row['status'],'provisional')
        self.assertEqual(row['known_quality_scores'],{})

    def test_verified_below_minimum_excluded(self):
        model={**BASE,'quality_scores':{'reasoning':45}}
        row=assess_planning_candidate({'dimensions':['reasoning']},model,100,200,500)
        self.assertEqual(row['status'],'excluded')
        self.assertEqual(row['reason'],'QUALITY_BELOW_THRESHOLD')

    def test_tools_and_context_are_hard_constraints(self):
        self.assertEqual(assess_planning_candidate({'dimensions':['agents']},BASE,100,200,500)['reason'],'TOOLS_UNSUPPORTED')
        self.assertEqual(assess_planning_candidate({'dimensions':['reasoning']},BASE,3500,200,1000)['reason'],'CONTEXT_TOO_SMALL')

    def test_instruction_following_is_nonblocking_but_retained(self):
        row=assess_planning_candidate({'dimensions':['reasoning','instruction_following']},BASE,100,200,500)
        self.assertEqual(row['status'],'qualified')
        self.assertEqual(row['required_dimensions'],['reasoning'])

if __name__=='__main__': unittest.main()
