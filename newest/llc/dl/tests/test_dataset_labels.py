import json
from pathlib import Path
import tempfile
import unittest

import pandas as pd


class DatasetLabelTests(unittest.TestCase):
    def test_partial_math_and_coding_preserve_unknown_dimensions(self):
        from dl.dataset_labels import map_category
        math = map_category('xroutebench', 'gsm8k')
        self.assertEqual(math['dimensions'], ['math'])
        self.assertEqual(math['dimension_mask'], ['math'])
        self.assertEqual(math['label_source'], 'dataset_proxy')
        code = map_category('llmrouterbench', 'humaneval')
        self.assertEqual(code['dimensions'], ['coding'])
        self.assertEqual(code['dimension_mask'], ['coding'])
        self.assertIn('mapping_version', code)

    def test_text_only_emotion_and_grid_never_imply_visual_or_korean(self):
        from dl.dataset_labels import map_category
        for name in ['meld', 'emorynlp', 'arc-agi', 'korbench']:
            with self.subTest(name=name):
                row = map_category('llmrouterbench', name)
                self.assertNotIn('multimodal', row['dimensions'] or [])
                self.assertNotIn('multilingual', row['dimensions'] or [])
        row = map_category('llmrouterbench', 'arc-agi')
        self.assertEqual(row['dimensions'], ['reasoning'])

    def test_unknown_and_mixed_categories_remain_missing_not_negative(self):
        from dl.dataset_labels import map_category
        for source, name in [('untrusted', 'gsm8k'), ('xroutebench', 'future_math'),
                             ('llmrouterbench', 'arenahard_creative_writing')]:
            row = map_category(source, name)
            self.assertIsNone(row['dimensions'])
            self.assertIsNone(row['dimension_mask'])
            self.assertEqual(row['label_source'], 'missing')

    def test_benchmark_format_wrappers_do_not_become_user_constraint_labels(self):
        from dl.dataset_labels import annotate_rows
        rows = pd.DataFrame([dict(source='xroutebench', dataset='gsm8k',
                                  prompt='Return only the final answer in \\boxed{3}.')])
        result = annotate_rows(rows)
        self.assertEqual(result.loc[0, 'dimensions'], ['math'])
        self.assertEqual(result.loc[0, 'dimension_mask'], ['math'])

    def test_export_preserves_targets_splits_and_inputs_and_refuses_overwrite(self):
        from dl.dataset_labels import prepare_proxy_dataset
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            src, dst = base/'source', base/'out'
            src.mkdir()
            rows = pd.DataFrame([
                dict(source='xroutebench', dataset='gsm8k', prompt='train prompt',
                     original_query='train query', split='train', model_id='a', input_tokens=7, output_tokens=13),
                dict(source='llmrouterbench', dataset='arenahard_creative_writing', prompt='valid prompt',
                     original_query='valid query', split='valid', model_id='a', input_tokens=9, output_tokens=25)])
            rows.to_parquet(src/'records.parquet', index=False)
            (src/'catalog.json').write_text('[{"model_id":"a"}]')
            report = prepare_proxy_dataset(src, dst)
            result = pd.read_parquet(dst/'records.parquet')
            pd.testing.assert_frame_equal(result[rows.columns], rows)
            self.assertEqual(report['records'], 2)
            self.assertEqual(report['proxy_records'], 1)
            self.assertEqual(report['missing_records'], 1)
            self.assertEqual(result.loc[0, 'label_source'], 'dataset_proxy')
            self.assertTrue((dst/'mapping_rules.json').exists())
            with self.assertRaises(ValueError):
                prepare_proxy_dataset(src, dst)
            rows['label_source'] = ['human', 'human']
            rows.to_parquet(src/'records.parquet', index=False)
            with self.assertRaisesRegex(ValueError, 'annotation'):
                prepare_proxy_dataset(src, base/'out2')


if __name__ == '__main__':
    unittest.main()
