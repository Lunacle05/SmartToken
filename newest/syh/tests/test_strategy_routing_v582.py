"""V5.8.2 routing regression using only synthetic test fixtures.

This test intentionally does NOT load, alter, or invent official YJR data.
It proves the algorithm CAN distinguish quality-vs-value when valid evidence
exists, and honestly falls back to cost when it does not.
"""
from copy import deepcopy
import unittest

from syh.src.planning_allocator import build_planning_routes


def req():
    return {'schema_version': '1.0', 'request_id': 'strategy-v582',
            'original_prompt': '先分析推理，再检索事实',
            'constraints': {'budget_usd': 0.01, 'quality_priority': 'balanced',
                            'max_subtasks': 4, 'allow_split': True},
            'generation': {'max_output_tokens': 80, 'temperature': 0.2}}


def task(tid, dims, deps=()):
    return {'subtask_id': tid, 'instruction': 'Analyze '+tid,
            'dimensions': list(dims), 'depends_on': list(deps),
            'input_refs': ['original_prompt'] + [str(t)+'.output' for t in deps],
            'output_type': 'text', 'dimension_confidence': {}}


def plan():
    return {'schema_version': '1.0', 'request_id': req()['request_id'],
            'direct_task': task('DIRECT', ['reasoning', 'knowledge']),
            'subtasks': [task('T1', ['reasoning']), task('T2', ['knowledge'], ['T1'])]}


def baseline():
    return {'schema_version': '1.0', 'request_id': req()['request_id'],
            'predictor_version': 'fixture-qwen-proxy',
            'predictions': [{'subtask_id': sid, 'model_id': 'qwen3-8b',
                             'input_tokens_est': 100, 'output_tokens_est': 100}
                            for sid in ('DIRECT', 'T1', 'T2')]}


def model(mid, reasoning, knowledge, price, verified=True):
    return {'model_id': mid, 'provider': 'synthetic_fixture', 'callable': False,
            'input_modalities': ['text'], 'context_window_tokens': 8192,
            'supports_tools': True, 'quality_evidence_verified': verified,
            'minimum_quality': {'reasoning': 50, 'knowledge': 50},
            'quality_scores': {'reasoning': reasoning, 'knowledge': knowledge},
            'input_usd_per_1m': price, 'output_usd_per_1m': price * 4,
            'quality_source': 'synthetic_test_only', 'price_date': 'test'}


def pool():
    return [model('low-cost-generalist', 70, 70, .2),
            model('reasoning-specialist', 95, 55, 2),
            model('knowledge-specialist', 55, 95, 2)]


def compute(models=None, task_plan=None):
    return build_planning_routes(req(), task_plan or plan(), baseline(), models or pool(),
                                 baseline_model_id='qwen3-8b')


class EvidenceAwareStrategyTests(unittest.TestCase):
    def test_genuine_tradeoff_can_choose_different_topology(self):
        output = compute()
        chosen = {r['preference']:r['route'] for r in output['recommendations']}
        self.assertEqual(chosen['cost_first']['plan_type'], 'direct')
        self.assertEqual(chosen['balanced']['plan_type'], 'direct')
        self.assertEqual(chosen['quality_first']['plan_type'], 'split')
        self.assertEqual(chosen['quality_first']['steps'][0]['model_id'], 'reasoning-specialist')
        self.assertEqual(chosen['quality_first']['steps'][1]['model_id'], 'knowledge-specialist')
        self.assertEqual(chosen['balanced']['steps'][0]['model_id'], 'low-cost-generalist')
        self.assertEqual(chosen['quality_first']['ranking_evidence']['quality_metric_value'], 95)
        self.assertEqual(chosen['balanced']['ranking_evidence']['quality_metric_value'], 70)
        self.assertGreater(chosen['quality_first']['estimated_total_cost_usd'],
                           chosen['balanced']['estimated_total_cost_usd'])
        for pref in ('cost_first','balanced','quality_first'):
            group = output['topology_comparison_by_preference'][pref]
            self.assertEqual(group['selected_plan_type'], chosen[pref]['plan_type'])
            self.assertEqual(sum(x['is_selected'] for x in group['structures'].values()), 1)
            self.assertIn('当前策略',group['selection_explanation'])
        self.assertEqual(chosen['quality_first']['steps'][1]['depends_on'], ['T1'])

    def test_breakdown_includes_actual_upstream_transfer_and_per_step_cost(self):
        output = compute()
        split = output['topology_comparison_by_preference']['quality_first']['structures']['split']['route']
        t1, t2 = split['steps']
        self.assertEqual(t1['base_input_tokens_est'], 100)
        self.assertEqual(t1['context_transfer_tokens_est'], 0)
        self.assertEqual(t2['base_input_tokens_est'], 100)
        self.assertEqual(t2['context_transfer_tokens_est'], 100)
        self.assertEqual(t2['input_tokens_est'], 200)
        self.assertEqual(t2['output_tokens_est'], 100)
        self.assertEqual(split['total_input_tokens_est'], 300)
        self.assertEqual(split['total_output_tokens_est'], 200)
        self.assertEqual(split['total_context_transfer_tokens_est'], 100)
        self.assertAlmostEqual(sum(s['estimated_step_cost_usd'] for s in split['steps']),
                               split['estimated_total_cost_usd'])
        self.assertTrue(output['planning_only'])
        self.assertFalse(output['execution_available'])

    def test_missing_all_quality_evidence_keeps_same_strategy_with_reason(self):
        unverified=[dict(m, quality_evidence_verified=False,
                         quality_scores={'reasoning':None,'knowledge':None}) for m in pool()]
        output=compute(unverified)
        chosen={r['preference']:r['route'] for r in output['recommendations']}
        self.assertEqual({r['plan_type'] for r in chosen.values()}, {'direct'})
        self.assertEqual({r['steps'][0]['model_id'] for r in chosen.values()}, {'low-cost-generalist'})
        for pref in ('balanced','quality_first'):
            self.assertEqual(chosen[pref]['ranking_evidence']['quality_metric_basis'], 'unavailable')
            self.assertIsNone(chosen[pref]['ranking_evidence']['quality_metric_value'])
            self.assertIn('完整预计费用',output['topology_comparison_by_preference'][pref]['selection_explanation'])
            self.assertIsNone(chosen[pref]['estimated_quality'])
        self.assertFalse(output['quality_priority_differentiated'])

    def test_independent_scores_only_rank_if_same_protocol_complete(self):
        p = pool()
        for m in p:
            m['quality_evidence_verified'] = False
            m['quality_scores'] = {'reasoning':None,'knowledge':None}
            m['independent_dimension_evidence'] = {'reasoning':85, 'knowledge':85}
            m['independent_evidence_protocol'] = 'fixture-shared-version'
        output=compute(p)
        self.assertEqual(output['topology_comparison_by_preference']['balanced']['structures']['direct']
                         ['ranking_evidence']['quality_metric_basis'], 'independent_same_protocol_observational')
        p[1]['independent_evidence_protocol'] = 'different-protocol'
        alt=compute(p)
        # Mixed protocols in an assignment must never produce a faux blended score.
        for pref in ('balanced','quality_first'):
            for kind in ('direct','split'):
                route=alt['topology_comparison_by_preference'][pref]['structures'][kind]['route']
                if route is None:continue
                protocols={next(m['independent_evidence_protocol'] for m in p if m['model_id']==s['model_id'])
                           for s in route['steps']}
                if len(protocols)>1:
                    self.assertIsNone(route['ranking_evidence']['quality_metric_value'])


if __name__=='__main__':
    unittest.main()
