import math
import unittest

import numpy as np
import torch


class FixedEncoder:
    def encode(self, texts, **_kwargs):
        return np.ones((len(texts), 4), dtype=np.float32)


class ModelTests(unittest.TestCase):
    def test_same_prompt_can_have_distinct_model_predictions(self):
        from dl.model import ModelAwareRegressor
        from dl.predictor import TokenPredictor

        network = ModelAwareRegressor(embedding_dim=4, num_models=2, hidden_dim=8)
        with torch.no_grad():
            for parameter in network.parameters():
                parameter.zero_()
            network.model_head.weight[0, -1] = math.log1p(10)
            network.model_head.weight[1, -1] = math.log1p(100)
        predictor = TokenPredictor(network, ["model-a", "model-b"], FixedEncoder())
        self.assertEqual(predictor.predict("Same question"), {"model-a": 10, "model-b": 100})

    def test_unknown_model_is_rejected(self):
        from dl.model import ModelAwareRegressor
        from dl.predictor import TokenPredictor

        predictor = TokenPredictor(ModelAwareRegressor(4, 2, 8), ["a", "b"], FixedEncoder())
        with self.assertRaisesRegex(ValueError, "unknown model"):
            predictor.predict("Question", ["c"])


if __name__ == "__main__":
    unittest.main()
