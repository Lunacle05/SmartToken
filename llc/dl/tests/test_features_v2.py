import dataclasses
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np


class CharacterTokenizer:
    def encode(self, text, add_special_tokens=False):
        return [ord(char) for char in text]

    def decode(self, tokens, **kwargs):
        return ''.join(chr(token) for token in tokens)

    def num_special_tokens_to_add(self, pair=False):
        return 2


class WindowEncoder:
    tokenizer = CharacterTokenizer()
    max_seq_length = 128

    def __init__(self):
        self.seen = []

    def encode(self, texts, **kwargs):
        self.seen.extend(texts)
        return np.asarray([[len(text), text.count('M'), text.count('Z')] for text in texts], dtype=np.float32)


class FeatureV2Tests(unittest.TestCase):
    def test_windows_cover_middle_and_ends_with_token_bound(self):
        from dl.features_v2 import FeatureConfigV2, prompt_windows
        config = FeatureConfigV2(window_tokens=20, max_windows=8)
        windows = prompt_windows('A' * 40 + 'M' * 80 + 'Z' * 40, CharacterTokenizer(), config)
        self.assertEqual(len(windows), 8)
        self.assertTrue(windows[0].startswith('A'))
        self.assertTrue(windows[-1].endswith('Z'))
        self.assertTrue(any('M' in window for window in windows[1:-1]))
        self.assertTrue(all(len(CharacterTokenizer().encode(window)) <= 20 for window in windows))

    def test_features_retain_first_pooled_last_and_full_text_constraints(self):
        from dl.features_v2 import FeatureConfigV2, STRUCTURE_FEATURE_NAMES, encode_prompt_features
        encoder = WindowEncoder()
        config = FeatureConfigV2(window_tokens=20)
        text = 'A' * 40 + 'M' * 80 + 'Z' * 40
        features = encode_prompt_features([text], encoder, config=config)
        self.assertEqual(features.shape, (1, 9 + len(STRUCTURE_FEATURE_NAMES)))
        self.assertEqual(features[0, 1], 0)
        self.assertGreater(features[0, 4], 0)
        self.assertEqual(features[0, 8], 20)
        changed = encode_prompt_features([text + '\nAnswer in 25 words.'], WindowEncoder(), config=config)
        self.assertFalse(np.array_equal(features[:, 9:], changed[:, 9:]))

    def test_cache_deduplicates_and_rejects_order_config_or_revision_mismatch(self):
        from dl.features_v2 import FeatureConfigV2, build_feature_cache, load_feature_cache, encode_prompt_features
        config = FeatureConfigV2(window_tokens=20)
        encoder = WindowEncoder()
        with tempfile.TemporaryDirectory() as directory:
            features, index = build_feature_cache(['Alpha', 'Beta', 'Alpha'], encoder, directory, config=config)
            self.assertEqual(index.tolist(), [0, 1, 0])
            self.assertEqual(encoder.seen, ['Alpha', 'Beta'])
            np.testing.assert_equal(features[index], encode_prompt_features(['Alpha', 'Beta', 'Alpha'], WindowEncoder(), config=config))
            for prompts, changed in [(['Beta', 'Alpha', 'Alpha'], config),
                                     (['Alpha', 'Beta', 'Alpha'], dataclasses.replace(config, max_windows=4)),
                                     (['Alpha', 'Beta', 'Alpha'], dataclasses.replace(config, encoder_revision='different'))]:
                with self.assertRaisesRegex(ValueError, 'does not match'):
                    load_feature_cache(prompts, directory, config=changed)
                with self.assertRaisesRegex(ValueError, 'does not match'):
                    build_feature_cache(prompts, encoder, directory, config=changed)

    def test_chinese_length_units_can_be_followed_by_chinese_text(self):
        from dl.features_v2 import structure_features, STRUCTURE_FEATURE_NAMES
        values = dict(zip(STRUCTURE_FEATURE_NAMES, structure_features('写500字并解释，用20个单词说明，限制100 tokens')))
        self.assertAlmostEqual(values['log_max_char_constraint'], np.log1p(500), places=5)
        self.assertAlmostEqual(values['log_max_word_constraint'], np.log1p(20), places=5)
        self.assertAlmostEqual(values['log_max_token_constraint'], np.log1p(100), places=5)

    def test_cache_rejects_corruption_and_nonfinite_features(self):
        from dl.features_v2 import build_feature_cache, load_feature_cache
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            build_feature_cache(['Alpha', 'Beta'], WindowEncoder(), path)
            np.save(path / 'row_index.npy', np.asarray([1, 0], dtype=np.int32))
            with self.assertRaisesRegex(ValueError, 'integrity'):
                load_feature_cache(['Alpha', 'Beta'], path)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            features, _index = build_feature_cache(['Alpha'], WindowEncoder(), path)
            features[0, 0] = np.nan
            np.save(path / 'features.npy', features)
            metadata = json.loads((path / 'metadata.json').read_text())
            metadata['file_sha256']['features.npy'] = hashlib.sha256((path / 'features.npy').read_bytes()).hexdigest()
            (path / 'metadata.json').write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, 'nonfinite'):
                load_feature_cache(['Alpha'], path)


if __name__ == '__main__':
    unittest.main()
