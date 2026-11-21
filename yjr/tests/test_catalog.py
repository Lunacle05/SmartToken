import unittest
from copy import deepcopy
from syh.src.mocks import load
from syh.src.contracts import ContractError
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.optimizer.constraints import is_feasible


class CatalogTests(unittest.TestCase):
    def test_default_unknown_rejected_and_mock_opt_in(self):
        plan, models = load('02_'), load('03_')
        matrix = Catalog(models).filter_candidates(plan)
        self.assertTrue(all(not x for x in matrix['eligible_models'].values()))
        self.assertEqual({r['reason_code'] for r in matrix['rejected']}, {'QUALITY_UNKNOWN'})
        self.assertEqual(Catalog(models, allow_unknown_quality=True).filter_candidates(plan)['eligible_models']['DIRECT'],
                         ['demo-model-a', 'demo-model-b'])

    def test_rejection_reasons(self):
        for change, dim, reason in [({'callable': False}, 'math', 'UNAVAILABLE'),
                                    ({'input_modalities': ['image']}, 'math', 'UNSUPPORTED_MODALITY'),
                                    ({}, 'multimodal', 'UNSUPPORTED_MODALITY'),
                                    ({}, 'agents', 'UNSUPPORTED_TOOLS'),
                                    ({'context_window_tokens': 0}, 'math', 'CONTEXT_TOO_SMALL')]:
            model, plan = load('03_')[0], load('02_')
            model.update(change)
            plan['direct_task']['dimensions'] = [dim]
            matrix = Catalog([model], allow_unknown_quality=True).filter_candidates(plan)
            self.assertIn(dict(subtask_id='DIRECT', model_id=model['model_id'], reason_code=reason), matrix['rejected'])

    def test_quality_each_dimension_and_source(self):
        model, task = load('03_')[0], load('02_')['subtasks'][0]
        model.update(quality_source='synthetic-same-scale', quality_scores=dict(coding=0.9, math=0.4))
        policy = dict(minimum_quality=dict(coding=0.5, math=0.5), allow_unknown_quality=True)
        self.assertEqual(is_feasible(task, model, policy), (False, 'QUALITY_RULE_FAILED'))
        policy['minimum_quality']['math'] = 0.4
        self.assertTrue(is_feasible(task, model, policy)[0])
        model['quality_source'] = None
        policy['allow_unknown_quality'] = False
        self.assertEqual(is_feasible(task, model, policy)[1], 'QUALITY_UNKNOWN')

    def test_window_complete_reservation_and_no_mutation(self):
        plan, models = load('02_'), load('03_')
        original = deepcopy(plan)
        for n, expected in [(8192, True), (8193, False)]:
            cat = Catalog(models, allow_unknown_quality=True,
                          token_reservations={('T2', 'demo-model-a'): (n-100, 100)})
            result = cat.filter_candidates(plan)
            self.assertEqual('demo-model-a' in result['eligible_models']['T2'], expected)
        self.assertEqual(plan, original)
        with self.assertRaises(ContractError):
            Catalog([dict(models[0], pricing={})])
        with self.assertRaises(ContractError):
            Catalog(models, minimum_quality={'math': float('nan')})
        for kwargs in (dict(minimum_quality=[]), dict(token_reservations=[]), dict(allow_unknown_quality=1)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ContractError):
                Catalog(models, **kwargs)

    def test_direct_only(self):
        plan = load('02_')
        plan['subtasks'] = []
        self.assertEqual(set(Catalog(load('03_')).filter_candidates(plan)['eligible_models']), {'DIRECT'})
