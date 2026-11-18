import unittest
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch
from optimization.interfaces import build_optimization_input
from optimization.solver import optimize
from tests import test_pipeline as fixtures


class OptimizationBoundaryTests(unittest.TestCase):
    def test_frozen_input_uses_existing_solver_and_complete_costs(self):
        from syh.src.mocks import load
        from yjr.src.model_catalog.catalog import Catalog
        result = fixtures.PipelineTests().pipeline().predict(fixtures.request())
        result['run_request']['constraints']['budget_usd'] = .05
        model = load('03_')[0]
        model['model_id'] = 'qwen3-8b'
        candidates = Catalog([model], allow_unknown_quality=True).filter_candidates(result['task_plan'])
        matrix = dict(result['prediction_matrix'], predictions=[
            dict(row, input_tokens_est=100) for row in result['prediction_matrix']['predictions']
            if row['model_id'] == 'qwen3-8b'])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'models.json'
            path.write_text(json.dumps([model]), encoding='utf-8')
            with patch.dict(os.environ, {'SMARTTOKEN_MODELS_PATH': str(path),
                            'SMARTTOKEN_INTEGRATION_ALLOW_UNKNOWN_QUALITY': '1'}):
                mapped = build_optimization_input(dict(result, prediction_matrix=matrix), candidates)
                decision = optimize(**mapped)
        self.assertEqual(decision['selected_plan'], 'direct')
        self.assertAlmostEqual(decision['estimated_total_cost_usd'], .000074)

    def test_complete_prediction_can_be_mapped_without_fabricated_prices(self):
        result = fixtures.PipelineTests().pipeline().predict(fixtures.request())
        candidates = {"request_id": result["request_id"], "candidates": [{"model_id": "qwen3-8b"}]}
        mapped = build_optimization_input(result, candidates)
        self.assertEqual(set(mapped), {"run_request", "task_plan", "prediction_matrix", "candidate_matrix"})
        self.assertIs(mapped["candidate_matrix"], candidates)
        with self.assertRaises(ValueError):
            optimize(**mapped)

    def test_partial_reviewed_mismatched_and_unknown_candidates_are_rejected(self):
        result = fixtures.PipelineTests().pipeline().predict(fixtures.request())
        for matrix in [{}, {"request_id": "other", "candidates": [{"model_id": "qwen3-8b"}]},
                       {"request_id": result["request_id"], "candidates": [{"model_id": "untrained"}]}]:
            with self.subTest(matrix=matrix), self.assertRaises(ValueError):
                build_optimization_input(result, matrix)
        partial = fixtures.PipelineTests().pipeline(True).predict(fixtures.request())
        with self.assertRaises(ValueError):
            build_optimization_input(partial, {"request_id": partial["request_id"], "candidates": [{"model_id": "qwen3-8b"}]})
