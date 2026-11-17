import unittest
from optimization.interfaces import build_optimization_input
from optimization.solver import optimize
from tests import test_pipeline as fixtures


class OptimizationBoundaryTests(unittest.TestCase):
    def test_complete_prediction_can_be_mapped_without_fabricated_prices(self):
        result = fixtures.PipelineTests().pipeline().predict(fixtures.request())
        candidates = {"request_id": result["request_id"], "candidates": [{"model_id": "qwen3-8b"}]}
        mapped = build_optimization_input(result, candidates)
        self.assertEqual(set(mapped), {"run_request", "task_plan", "prediction_matrix", "candidate_matrix"})
        self.assertIs(mapped["candidate_matrix"], candidates)
        with self.assertRaises(NotImplementedError):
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
