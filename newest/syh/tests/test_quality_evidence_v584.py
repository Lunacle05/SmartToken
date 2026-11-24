"""V5.8.4 synthetic-only YJR/SYH quality/strategy contract tests.

These values are deliberately TEST FIXTURES. They are NOT public benchmark
observations, they do not edit YJR's frozen research data, and they never
perform a model inference or certify a provider's final answer quality.
"""
from copy import deepcopy
import unittest

from syh.src.planning_allocator import build_planning_routes
from syh.tests.test_strategy_routing_v582 import req, plan, baseline, model, pool
from yjr.src.model_catalog.planning_catalog import assess_planning_candidate


def research_pool():
    low = model('budget-model', None, None, .1, verified=False)
    high = model('research-specialist', None, None, 3, verified=False)
    mid = model('research-mid', None, None, 1, verified=False)
    for row in (low, high, mid):
        row['quality_scores'] = {'reasoning': None, 'knowledge': None}
        row['independent_evidence_protocol'] = 'synthetic-one-protocol'
    low['independent_dimension_evidence'] = {}
    mid['independent_dimension_evidence'] = {'reasoning': 80}
    high['independent_dimension_evidence'] = {'reasoning': 95}
    return [low, high, mid]


def routes(models, *, task_plan=None):
    return build_planning_routes(req(), task_plan or plan(), baseline(), models,
                                 baseline_model_id='qwen3-8b')


class QualityEvidenceStrategyTests(unittest.TestCase):
    def test_quality_can_choose_measured_specialist_without_faking_completeness(self):
        result = routes(research_pool())
        chosen = {r['preference']: r['route'] for r in result['recommendations']}
        self.assertEqual(chosen['cost_first']['plan_type'], 'direct')
        self.assertEqual(chosen['balanced']['plan_type'], 'direct')
        self.assertEqual(chosen['quality_first']['plan_type'], 'direct')
        self.assertEqual(chosen['cost_first']['steps'][0]['model_id'], 'budget-model')
        self.assertEqual(chosen['balanced']['steps'][0]['model_id'], 'budget-model')
        self.assertEqual(chosen['quality_first']['steps'][0]['model_id'], 'research-specialist')
        self.assertGreater(chosen['quality_first']['estimated_total_cost_usd'],
                           chosen['cost_first']['estimated_total_cost_usd'])
        quality = chosen['quality_first']['ranking_evidence']
        self.assertIsNone(quality['quality_metric_value'])
        self.assertEqual(quality['quality_metric_basis'], 'unavailable')
        self.assertEqual(quality['partial_same_protocol_observed_dimensions'], 1)
        self.assertEqual(quality['partial_total_required_dimensions'], 2)
        self.assertEqual(quality['partial_same_protocol_coverage_share'], .5)
        self.assertEqual(quality['partial_observed_only_task_bottleneck'], 95)
        self.assertTrue(quality['partial_research_observations_not_verified_quality'])
        self.assertFalse(chosen['quality_first']['answer_quality_verified'])
        self.assertEqual(chosen['quality_first']['quality_evidence_status'], 'incomplete')
        self.assertFalse(chosen['quality_first']['runnable'])
        self.assertTrue(result['planning_only'])
        self.assertFalse(result['execution_available'])
        self.assertIn('证据', result['topology_comparison_by_preference']['quality_first']['selection_explanation'])

    def test_split_can_select_best_measured_subtask_without_scoring_unmeasured_task(self):
        result = routes(research_pool())
        split = result['topology_comparison_by_preference']['quality_first']['structures']['split']['route']
        self.assertEqual(split['steps'][0]['model_id'], 'research-specialist')
        self.assertEqual(split['steps'][1]['model_id'], 'budget-model')
        self.assertIsNone(split['ranking_evidence']['quality_metric_value'])
        self.assertEqual(split['ranking_evidence']['partial_same_protocol_coverage_share'], .5)
        self.assertIsNone(split['ranking_evidence']['partial_observed_research_bottleneck'])
        self.assertEqual(split['ranking_evidence']['partial_observed_only_task_bottleneck'], 95)
        self.assertFalse(split['answer_quality_verified'])

    def test_cost_first_is_not_displaced_by_evidence_rich_more_expensive_model(self):
        models=research_pool()
        models[1]['quality_evidence_verified'] = True
        models[1]['quality_scores'] = {'reasoning': 95, 'knowledge': 90}
        result=routes(models)
        cheapest=next(r['route'] for r in result['recommendations'] if r['preference']=='cost_first')
        self.assertEqual(cheapest['steps'][0]['model_id'], 'budget-model')
        self.assertEqual(cheapest['quality_evidence_status'], 'incomplete')

    def test_absent_quality_scores_never_create_three_fake_routes(self):
        models=research_pool()
        for m in models:
            m['independent_dimension_evidence'] = {}
        result=routes(models)
        identities={(r['route']['plan_type'], tuple(s['model_id'] for s in r['route']['steps']))
                    for r in result['recommendations']}
        self.assertEqual(identities, {('direct', ('budget-model',))})
        for r in result['recommendations']:
            q=r['route']['ranking_evidence']
            self.assertIsNone(q['quality_metric_value'])
            self.assertEqual(q['partial_same_protocol_observed_dimensions'], 0)
            self.assertTrue(q['unknown_quality_assumed_zero'] is False)

    def test_different_protocols_are_not_treated_as_comparable_scores(self):
        models=research_pool()
        models[2]['independent_evidence_protocol']='synthetic-incompatible-protocol'
        # Same dimensions are observed but different protocols; prefer the
        # cheaper evidence-bearing research candidate, NOT the higher number.
        models[2]['independent_dimension_evidence']={'reasoning': 99}
        result=routes(models)
        direct=result['topology_comparison_by_preference']['quality_first']['structures']['direct']['route']
        self.assertEqual(direct['steps'][0]['model_id'], 'research-mid')
        self.assertIsNone(direct['ranking_evidence']['quality_metric_value'])

    def test_task_candidate_assessment_exposes_observed_scope_not_pass(self):
        m=research_pool()[1]
        t=plan()['direct_task']
        assessment=assess_planning_candidate(t,m,100,100,80)
        self.assertEqual(assessment['status'],'provisional')
        self.assertFalse(assessment['independent_benchmark_complete'])
        self.assertIsNone(assessment['independent_benchmark_mean'])
        self.assertEqual(assessment['independent_partial_mean_observed_only'],95)
        self.assertEqual(assessment['independent_observed_dimensions'],['reasoning'])
        self.assertEqual(assessment['independent_total_dimensions'],2)
        self.assertIn('knowledge',assessment['independent_benchmark_missing'])

    def test_three_distinct_choices_when_shared_full_scale_has_a_middle_knee(self):
        # All candidates are measured on the same synthetic HISTORICAL scale.
        # Three options are Pareto-efficient: low cost, middle knee, best score.
        models=[model('economy',60,60,.2,True),
                model('middle',82,82,.5,True),
                model('premium',96,96,2.0,True)]
        r=req()
        r['constraints']['allow_split']=False
        output=build_planning_routes(r,plan(),baseline(),models,
                                     baseline_model_id='qwen3-8b')
        selected={entry['preference']:entry['route']['steps'][0]['model_id']
                  for entry in output['recommendations']}
        self.assertEqual(selected,{'cost_first':'economy',
                                   'balanced':'middle',
                                   'quality_first':'premium'})
        self.assertEqual(len(output['routes']),3)
        self.assertTrue(all(entry['route']['quality_evidence_status']=='configured'
                            for entry in output['recommendations']))

    def test_existing_fully_scored_quality_vs_value_objective_remains(self):
        result=routes(pool())
        chosen={r['preference']:r['route'] for r in result['recommendations']}
        self.assertEqual(chosen['cost_first']['plan_type'],'direct')
        self.assertEqual(chosen['balanced']['plan_type'],'direct')
        self.assertEqual(chosen['quality_first']['plan_type'],'split')
        self.assertEqual(chosen['quality_first']['ranking_evidence']['quality_metric_value'],95)
        self.assertEqual(chosen['balanced']['ranking_evidence']['quality_metric_value'],70)


if __name__=='__main__':
    unittest.main()
