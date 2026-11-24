import json
import math
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from unittest.mock import patch

from dl.tests.test_features_v2 import WindowEncoder


class PredictorV2Tests(unittest.TestCase):
    def test_saved_artifact_reload_preserves_model_identity_and_training_features(self):
        from dl.features_v2 import FeatureConfigV2, encode_prompt_features
        from dl.model import ModelAwareRegressor
        from dl.predictor_v2 import TokenPredictorV2
        config = FeatureConfigV2(window_tokens=20)
        text = 'Explain this in 30 words.'
        features = encode_prompt_features([text], WindowEncoder(), config=config)
        model = ModelAwareRegressor(features.shape[1], 2, hidden_dim=8)
        with torch.no_grad():
            for parameter in model.parameters():
                parameter.zero_()
            model.model_head.weight[0, -1] = math.log1p(10)
            model.model_head.weight[1, -1] = math.log1p(100)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            torch.save(model.state_dict(), path / 'model.pt')
            (path / 'model_config.json').write_text(json.dumps({
                'architecture': 'model_aware_v2', 'feature_config': asdict(config),
                'embedding_dim': features.shape[1], 'model_ids': ['a', 'b'], 'hidden_dim': 8,
            }))
            predictor = TokenPredictorV2.load(path, encoder=WindowEncoder())
            self.assertEqual(predictor.predict(text, ['b', 'a']), {'b': 100, 'a': 10})
            np.testing.assert_equal(predictor.features(text), features)
            with self.assertRaisesRegex(ValueError, 'unknown model'):
                predictor.predict(text, ['missing'])

    def test_mixed_loss_has_finite_gradient_even_for_extreme_predictions(self):
        from dl.train_v2 import mixed_token_loss
        prediction = torch.tensor([-1e4, 2.0, 1e4], requires_grad=True)
        targets = torch.log1p(torch.tensor([1., 100., 1e6]))
        loss = mixed_token_loss(prediction, targets, raw_loss_weight=0.2)
        loss.backward()
        self.assertTrue(torch.isfinite(loss))
        self.assertTrue(torch.isfinite(prediction.grad).all())
        self.assertTrue((prediction.grad.abs() > 0).all())

    def test_training_saves_validation_only_then_explicit_evaluation_reloads(self):
        from dl.train_v2 import train_predictor_v2, evaluate_saved_predictor
        rows = pd.DataFrame([
            {'prompt': prompt, 'original_query': prompt, 'source': 'llmrouter', 'dataset': 'unit',
             'model_id': model, 'split': split, 'output_tokens': tokens}
            for prompt, split, tokens in [('train', 'train', 10), ('valid', 'valid', 20), ('test', 'test', 1000)]
            for model in ['a', 'b']])
        catalog = [{'model_id': model, 'pools': ['llmrouter_small']} for model in ['a', 'b']]
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data = base / 'data'
            data.mkdir()
            (data / 'catalog.json').write_text(json.dumps(catalog))
            with patch('dl.train_v2.pd.read_parquet', return_value=rows):
                report = train_predictor_v2(data, base / 'model', cache_dir=base / 'cache',
                                            encoder=WindowEncoder(), epochs=1, batch_size=2, hidden_dim=8)
                self.assertIn('mae', report['overall'])
                self.assertFalse((base / 'model' / 'test_metrics.json').exists())
                self.assertEqual(pd.read_csv(base / 'model' / 'validation_predictions.csv')['original_query'].tolist(), ['valid', 'valid'])
                test = evaluate_saved_predictor(data, base / 'model', cache_dir=base / 'cache', encoder=WindowEncoder())
                self.assertEqual(test['overall']['count'], 2)
                self.assertEqual(pd.read_csv(base / 'model' / 'test_predictions.csv')['original_query'].tolist(), ['test', 'test'])


if __name__ == '__main__':
    unittest.main()
