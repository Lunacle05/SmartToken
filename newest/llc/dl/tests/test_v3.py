import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from dl.tests.test_features_v2 import WindowEncoder


def write_records(base):
    data = base / 'data'
    data.mkdir()
    rows = pd.DataFrame([
        {'prompt': f'{split} task', 'original_query': f'{split} question', 'group_id': split,
         'source': 'llmrouter', 'dataset': 'synthetic_engineering_only', 'model_id': model,
         'split': split, 'output_tokens': tokens + offset,
         'dimensions': dimensions, 'label_source': source}
        for split, tokens in [('train', 10), ('valid', 30), ('test', 100)]
        for model in ['a', 'b']
        for offset, dimensions, source in [(0, ['coding', 'math'], 'human'),
                                           (20, [], 'ml'), (40, None, None)]])
    rows.to_parquet(data / 'records.parquet', index=False)
    (data / 'catalog.json').write_text(json.dumps([
        {'model_id': model, 'pools': ['llmrouter_small']} for model in ['a', 'b']]))
    return data, rows


class V3Tests(unittest.TestCase):
    def test_labels_affect_network_prediction_not_only_metadata(self):
        from dl.features_v3 import encode_labeled_features
        from dl.model import ModelAwareRegressor
        from dl.predictor_v3 import TokenPredictorV3
        features = encode_labeled_features(['same'], WindowEncoder(), dimensions=[[]], label_sources=['human'])
        network = ModelAwareRegressor(features.shape[1], 1, hidden_dim=2)
        with torch.no_grad():
            for value in network.parameters():
                value.zero_()
            network.shared[0].weight[0, features.shape[1] - 20] = 1  # coding bit; network appends length
            network.shared[2].weight[0, 0] = 1
            network.model_head.weight[0, 0] = 2
            network.model_head.weight[0, -1] = 2
        predictor = TokenPredictorV3(network, ['a'], WindowEncoder())
        empty = predictor.predict('same', dimensions=[], label_source='human')
        coding = predictor.predict('same', dimensions=['coding'], label_source='human')
        self.assertGreater(coding['a'], empty['a'])
        with self.assertRaises(ValueError):
            predictor.predict('same', dimensions=['coding'])
        with self.assertRaisesRegex(ValueError, 'unknown model'):
            predictor.predict('same', ['missing'])

    def test_real_train_reload_eval_and_same_split_no_label_ablation(self):
        from dl.train_v3 import train_predictor_v3, evaluate_saved_predictor
        from dl.predictor_v3 import TokenPredictorV3
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data, rows = write_records(base)
            common = dict(cache_dir=base / 'cache', encoder=WindowEncoder(), epochs=2,
                          batch_size=6, hidden_dim=8, device='cpu', seed=13)
            report = train_predictor_v3(data, base / 'labeled', **common)
            baseline = train_predictor_v3(data, base / 'baseline', use_label_features=False, **common)
            self.assertEqual(report['overall']['count'], 6)
            self.assertEqual(baseline['overall']['count'], 6)
            self.assertFalse((base / 'labeled' / 'test_metrics.json').exists())
            metadata = json.loads((base / 'labeled' / 'model_config.json').read_text())
            ablation = json.loads((base / 'baseline' / 'model_config.json').read_text())
            self.assertEqual(metadata['records_sha256'], ablation['records_sha256'])
            self.assertTrue(metadata['records_sha256'])
            self.assertTrue(metadata['split_records_sha256']['test'])
            self.assertEqual(metadata['label_source_counts']['train'], {'human': 2, 'ml': 2, 'dataset_proxy': 0, 'missing': 2})
            self.assertEqual(metadata['embedding_dim'], ablation['embedding_dim'] + 21)
            predictor = TokenPredictorV3.load(base / 'labeled', encoder=WindowEncoder())
            expected = predictor.predict('valid task', dimensions=['coding', 'math'], label_source='human')
            saved = pd.read_csv(base / 'labeled' / 'validation_predictions.csv')
            self.assertEqual(expected, {'a': int(saved.iloc[0]['predicted_output_tokens']),
                                        'b': int(saved.iloc[3]['predicted_output_tokens'])})
            for offset, dimensions, source in [(1, [], 'ml'), (2, None, None)]:
                self.assertEqual(predictor.predict('valid task', dimensions=dimensions, label_source=source),
                                 {'a': int(saved.iloc[offset]['predicted_output_tokens']),
                                  'b': int(saved.iloc[offset + 3]['predicted_output_tokens'])})
            baseline_predictor = TokenPredictorV3.load(base / 'baseline', encoder=WindowEncoder())
            np.testing.assert_array_equal(baseline_predictor.features('same', dimensions=['coding'], label_source='human'),
                                          baseline_predictor.features('same', dimensions=[], label_source='ml'))
            heldout = evaluate_saved_predictor(data, base / 'labeled', cache_dir=base / 'cache', device='cpu')
            self.assertEqual(heldout['overall']['count'], 6)
            self.assertEqual(pd.read_csv(base / 'labeled' / 'test_predictions.csv')['original_query'].unique().tolist(), ['test question'])
            with self.assertRaisesRegex(ValueError, 'already'):
                evaluate_saved_predictor(data, base / 'labeled', cache_dir=base / 'cache', device='cpu')
            metadata['label_schema']['labels'].reverse()
            (base / 'labeled' / 'model_config.json').write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, 'schema'):
                TokenPredictorV3.load(base / 'labeled', encoder=WindowEncoder())

    def test_missing_data_disclosed_and_malformed_records_rejected_before_cache(self):
        from dl.train_v3 import train_predictor_v3
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data, rows = write_records(base)
            for field, value in [('label_source', 'unknown'), ('output_tokens', float('nan')),
                                  ('dimensions', ['unknown']), ('label_policy_version', '0.5.0')]:
                broken = rows.copy()
                broken.at[0, field] = value
                broken.to_parquet(data / 'records.parquet', index=False)
                with self.subTest(field=field), self.assertRaises(ValueError):
                    train_predictor_v3(data, base / field, cache_dir=base / 'cache',
                                       encoder=WindowEncoder(), epochs=1)
                self.assertFalse((base / 'cache').exists())
            missing = rows.drop(columns=['dimensions', 'label_source'])
            missing.to_parquet(data / 'records.parquet', index=False)
            report = train_predictor_v3(data, base / 'missing', cache_dir=base / 'cache',
                                        encoder=WindowEncoder(), epochs=1, hidden_dim=4, device='cpu')
            self.assertFalse(report['label_evidence']['has_labeled_training_rows'])
            self.assertEqual(report['label_source_counts']['train']['missing'], 6)

    def test_group_leakage_and_changed_evaluation_data_are_rejected(self):
        from dl.train_v3 import train_predictor_v3, evaluate_saved_predictor
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data, rows = write_records(base)
            for field in ('group_id', 'request_id', 'source_prompt', 'prompt'):
                broken = rows.copy()
                broken[field] = 'same whole example'
                broken.to_parquet(data / 'records.parquet', index=False)
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'split|group'):
                    train_predictor_v3(data, base / 'bad', cache_dir=base / 'cache', encoder=WindowEncoder(), epochs=1)
            rows.to_parquet(data / 'records.parquet', index=False)
            train_predictor_v3(data, base / 'good', cache_dir=base / 'cache', encoder=WindowEncoder(),
                               epochs=1, hidden_dim=4, device='cpu')
            rows.loc[rows['split'].eq('test'), 'output_tokens'] += 1
            rows.to_parquet(data / 'records.parquet', index=False)
            with self.assertRaisesRegex(ValueError, 'records differ'):
                evaluate_saved_predictor(data, base / 'good', cache_dir=base / 'cache', device='cpu')

    def test_partial_dataset_proxy_roundtrip_uses_known_mask(self):
        from dl.train_v3 import train_predictor_v3
        from dl.predictor_v3 import TokenPredictorV3
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data, rows = write_records(base)
            rows['dimensions'] = [['coding'] for _ in range(len(rows))]
            rows['dimension_mask'] = [['coding'] for _ in range(len(rows))]
            rows['label_source'] = 'dataset_proxy'
            rows.to_parquet(data / 'records.parquet', index=False)
            train_predictor_v3(data, base / 'proxy', cache_dir=base / 'cache', encoder=WindowEncoder(),
                               epochs=1, hidden_dim=4, device='cpu')
            predictor = TokenPredictorV3.load(base / 'proxy', encoder=WindowEncoder())
            proxy = predictor.features('train task', dimensions=['coding'], label_source='dataset_proxy',
                                       dimension_mask=['coding'])
            human = predictor.features('train task', dimensions=['coding'], label_source='human')
            self.assertEqual(proxy[0, -12], 1)
            self.assertEqual(proxy[0, -13], 0)
            self.assertEqual(human[0, -13], 1)
            self.assertFalse(np.array_equal(proxy, human))
            metadata = json.loads((base / 'proxy' / 'model_config.json').read_text())
            self.assertEqual(metadata['label_source_counts']['train']['dataset_proxy'], 6)

    def test_dependent_records_require_identifiable_whole_example_parent(self):
        from dl.train_v3 import train_predictor_v3
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data, rows = write_records(base)
            for field, value in [('depends_on', ['step1']), ('input_refs', ['step1.output'])]:
                broken = rows.drop(columns=['group_id']).copy()
                broken[field] = [value for _ in range(len(broken))]
                broken.to_parquet(data / 'records.parquet', index=False)
                with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'parent|group'):
                    train_predictor_v3(data, base / field, cache_dir=base / 'cache',
                                       encoder=WindowEncoder(), epochs=1, hidden_dim=4, device='cpu')
                self.assertFalse((base / 'cache').exists())


if __name__ == '__main__':
    unittest.main()
