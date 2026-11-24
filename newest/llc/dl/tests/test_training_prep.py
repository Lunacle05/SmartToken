import math
import unittest

import numpy as np
import pandas as pd


class TrainingPreparationTests(unittest.TestCase):
    def test_split_guard_normalizes_case_and_whitespace(self):
        from dl.train import validate_question_splits

        rows = pd.DataFrame({"original_query": ["  Same   question", "same question  "], "split": ["train", "test"]})
        with self.assertRaisesRegex(ValueError, "multiple splits"):
            validate_question_splits(rows)

    def test_rows_map_to_correct_model_head_and_log_target(self):
        from dl.train import prepare_training_arrays

        rows = pd.DataFrame({
            "prompt": ["short", "longer prompt", "short"],
            "model_id": ["b", "a", "a"],
            "output_tokens": [9, 99, 19],
            "split": ["train", "valid", "test"],
        })
        vectors = np.asarray([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
        index = np.asarray([0, 1, 0], dtype=np.int32)
        arrays = prepare_training_arrays(rows, vectors, index, ["a", "b"])
        self.assertEqual(arrays["model_indices"].tolist(), [1, 0, 0])
        self.assertEqual(arrays["text_lengths"].tolist(), [5.0, 13.0, 5.0])
        self.assertEqual(arrays["text_vectors"].tolist(), [[1.0, 2.0], [3.0, 4.0], [1.0, 2.0]])
        self.assertAlmostEqual(arrays["targets_log"][0], math.log1p(9), places=5)
        self.assertEqual(arrays["train_mask"].tolist(), [True, False, False])

    def test_missing_catalog_model_fails_before_training(self):
        from dl.train import prepare_training_arrays

        rows = pd.DataFrame({"prompt": ["q"], "model_id": ["unknown"], "output_tokens": [10], "split": ["train"]})
        with self.assertRaisesRegex(ValueError, "outside catalog"):
            prepare_training_arrays(rows, np.ones((1, 2), dtype=np.float32), np.asarray([0]), ["known"])


if __name__ == "__main__":
    unittest.main()
