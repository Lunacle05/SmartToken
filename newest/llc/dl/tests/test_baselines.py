import math
import unittest

import numpy as np
import pandas as pd


class BaselineTests(unittest.TestCase):
    def test_pool_metrics_and_matched_question_comparisons(self):
        from dl.metrics import evaluate_predictions

        rows = pd.DataFrame({
            "source": ["llmrouterbench"] * 5,
            "dataset": ["math"] * 5,
            "original_query": ["Q1", "Q1", "Q2", "Q2", "Q3"],
            "model_id": ["a", "b", "a", "b", "a"],
            "output_tokens": [10, 20, 10, 20, 10],
        })
        catalog = [
            {"model_id": "a", "pools": ["llmrouter_small"]},
            {"model_id": "b", "pools": ["llmrouter_flagship"]},
        ]
        report = evaluate_predictions(rows, [11, 22, 13, 24, 10], catalog=catalog)
        self.assertEqual(report["by_pool"]["llmrouter_small"]["count"], 3)
        pair = report["matched_pairs"]["llmrouterbench/math/a/b"]
        self.assertEqual(pair["shared_questions"], 2)
        self.assertAlmostEqual(pair["mae_a"], 2.0)
        self.assertAlmostEqual(pair["mae_b"], 3.0)

    def test_model_mean_uses_training_rows_only(self):
        from dl.baselines import fit_mean_baseline, predict_mean_baseline

        train = pd.DataFrame({"model_id": ["a", "a", "b"], "output_tokens": [10, 30, 7]})
        model = fit_mean_baseline(train)
        validation = pd.DataFrame({"model_id": ["a", "b"], "output_tokens": [1000, 1000]})
        self.assertEqual(predict_mean_baseline(model, validation).tolist(), [20.0, 7.0])

    def test_unknown_model_is_not_silently_assigned_global_mean(self):
        from dl.baselines import fit_mean_baseline, predict_mean_baseline

        model = fit_mean_baseline(pd.DataFrame({"model_id": ["a"], "output_tokens": [10]}))
        with self.assertRaisesRegex(ValueError, "unknown model"):
            predict_mean_baseline(model, pd.DataFrame({"model_id": ["b"]}))

    def test_metrics_are_computed_in_original_token_units(self):
        from dl.metrics import evaluate_predictions

        rows = pd.DataFrame({"source": ["xroutebench", "xroutebench"], "model_id": ["a", "a"], "output_tokens": [10, 20]})
        result = evaluate_predictions(rows, [12, 17])
        self.assertEqual(result["overall"]["count"], 2)
        self.assertAlmostEqual(result["overall"]["mae"], 2.5)
        self.assertAlmostEqual(result["overall"]["rmse"], math.sqrt(6.5))
        self.assertEqual(result["by_model"]["a"]["count"], 2)

    def test_xgboost_features_keep_model_identity_separate(self):
        from dl.baselines import build_xgb_features

        matrix = build_xgb_features(
            np.asarray([[1, 2], [3, 4]], dtype=np.float32),
            np.asarray([1, 0], dtype=np.int64),
            np.asarray([4, 8], dtype=np.float32),
            num_models=2,
        )
        self.assertEqual(matrix.shape, (2, 5))
        self.assertEqual(matrix[:, :2].tolist(), [[1.0, 2.0], [3.0, 4.0]])
        self.assertEqual(matrix[:, 3:].tolist(), [[0.0, 1.0], [1.0, 0.0]])
        self.assertAlmostEqual(float(matrix[0, 2]), math.log1p(4), places=5)


if __name__ == "__main__":
    unittest.main()
