"""LLC boundary regression tests, with explicit synthetic catalogs and counters."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from syh.src.contracts import ContractError
from syh.src.llc_handoff import optimize_prediction, prepare_prediction
from syh.src.mocks import load
from syh.src.optimizer.costs import CostPolicy
from yjr.src.model_catalog.catalog import Catalog
from yjr.src.model_catalog.real_catalog import RealCatalog


ROOT = Path(__file__).resolve().parents[2]


def evidence(name='english'):
    llc_root = ROOT if (ROOT/'pipeline.py').is_file() else ROOT/'llc'
    return json.loads((llc_root / f'docs/evidence/prediction-{name}.json').read_text(encoding='utf-8'))


class SyntheticCatalog(Catalog):
    def cost_policy(self):
        return CostPolicy(allow_unknown_quality=True)


class LLCHandoffTests(unittest.TestCase):
    def catalog(self):
        model = load('03_')[0]
        model['model_id'] = 'qwen3-8b'
        return SyntheticCatalog([model], allow_unknown_quality=True)

    def test_recorded_prediction_zero_budget_is_infeasible(self):
        result = evidence()
        original = deepcopy(result)
        counted = []
        def counter(mid, prompt):
            counted.append((mid, prompt))
            return 100
        decision = optimize_prediction(result, self.catalog(), counter)
        self.assertEqual(decision['status'], 'infeasible')
        self.assertEqual(len(counted), 1)
        self.assertEqual(result, original)

    def test_recorded_dl_output_reaches_existing_solver(self):
        result = evidence()
        result['run_request']['constraints']['budget_usd'] = .05
        inputs = prepare_prediction(result, self.catalog(), lambda *_: 100)
        source = next(p for p in result['prediction_matrix']['predictions'] if p['model_id'] == 'qwen3-8b')
        self.assertEqual(inputs['predictions']['predictions'][0]['output_tokens_est'], source['output_tokens_est'])
        decision = optimize_prediction(result, self.catalog(), lambda *_: 100)
        self.assertEqual(decision['selected_plan'], 'direct')
        self.assertAlmostEqual(decision['estimated_total_cost_usd'],
                               (100 * .5 + source['output_tokens_est'] * 2) / 1_000_000)

    def test_real_catalog_has_no_executable_candidates(self):
        decision = optimize_prediction(evidence(), RealCatalog(), None)
        self.assertEqual(decision['status'], 'infeasible')

    def test_review_context_and_planner_calls_are_blocked(self):
        for name in ('chinese', 'dependent', 'hybrid-chinese', 'hybrid-dependent'):
            with self.subTest(name=name), self.assertRaises(ContractError):
                optimize_prediction(evidence(name), self.catalog(), lambda *_: 100)
        result = evidence()
        result['planning_audit']['llm_calls'] = [{'usage': {'input_tokens': 20}}]
        with self.assertRaisesRegex(ContractError, 'Planner calls'):
            optimize_prediction(result, self.catalog(), lambda *_: 100)

    def test_missing_duplicate_untrained_and_invalid_counts_are_blocked(self):
        result = evidence()
        row = next(p for p in result['prediction_matrix']['predictions'] if p['model_id'] == 'qwen3-8b')
        variants = []
        missing = deepcopy(result)
        missing['prediction_matrix']['predictions'].remove(row)
        variants.append(missing)
        duplicate = deepcopy(result)
        duplicate['prediction_matrix']['predictions'].append(deepcopy(row))
        variants.append(duplicate)
        mismatched = deepcopy(result)
        mismatched['request_id'] = 'other'
        variants.append(mismatched)
        for item in variants:
            with self.assertRaises(ContractError):
                optimize_prediction(item, self.catalog(), lambda *_: 100)
        for value in (None, 0, True, -1, 1.5):
            with self.subTest(value=value), self.assertRaises(ContractError):
                optimize_prediction(result, self.catalog(), lambda *_: value)
        model = load('03_')[0]
        untrained = SyntheticCatalog([model], allow_unknown_quality=True)
        with self.assertRaisesRegex(ContractError, 'Missing trained prediction'):
            optimize_prediction(result, untrained, lambda *_: 100)
