import unittest

import numpy as np


class DimensionsTests(unittest.TestCase):
    def test_fixed_order_and_missing_are_distinct_from_reviewed_empty(self):
        from dl.dimensions import LABELS, encode_dimensions
        self.assertEqual(LABELS, ('agents', 'coding', 'reasoning', 'knowledge', 'math',
                                  'multilingual', 'multimodal', 'instruction_following'))
        np.testing.assert_array_equal(encode_dimensions(['math', 'coding'], 'human'),
                                      [0, 1, 0, 0, 1, 0, 0, 0] + [1] * 8 + [1, 1, 0, 0, 0])
        np.testing.assert_array_equal(encode_dimensions([], 'ml'),
                                      [0] * 8 + [1] * 8 + [1, 0, 1, 0, 0])
        np.testing.assert_array_equal(encode_dimensions(None),
                                      [0] * 16 + [0, 0, 0, 0, 1])
        self.assertFalse(np.array_equal(encode_dimensions(None), encode_dimensions([], 'human')))

    def test_strict_provenance_and_labels_reject_unknown_duplicates_and_nan(self):
        from dl.dimensions import encode_dimensions
        for labels, source in [([], None), (['coding'], 'missing'), (None, 'human'),
                               ([], 'predicted'), (['unknown'], 'human'),
                               (['math', 'math'], 'human'), ('math', 'human'),
                               ([float('nan')], 'human'), (float('nan'), None),
                               (None, float('nan'))]:
            with self.subTest(labels=labels, source=source), self.assertRaises(ValueError):
                encode_dimensions(labels, source)

    def test_dataset_proxy_requires_partial_known_mask_and_never_implies_negative_labels(self):
        from dl.dimensions import encode_dimensions
        np.testing.assert_array_equal(
            encode_dimensions(['coding'], 'dataset_proxy', dimension_mask=['coding']),
            [0, 1, 0, 0, 0, 0, 0, 0] + [0, 1, 0, 0, 0, 0, 0, 0] + [1, 0, 0, 1, 0])
        for labels, source, mask in [(['coding'], 'dataset_proxy', None),
                                     (['coding'], 'dataset_proxy', ['math']),
                                     (None, None, []), ([], 'human', ['unknown']),
                                     (['coding'], 'ml', []), ([], 'human', ['math', 'math'])]:
            with self.subTest(labels=labels, source=source, mask=mask), self.assertRaises(ValueError):
                encode_dimensions(labels, source, dimension_mask=mask)

    def test_supplied_taxonomy_policy_must_match_supported_capability_definitions(self):
        from dl.dimensions import label_schema, validate_label_policy_version
        for policy in (None, '0.5.1'):
            validate_label_policy_version(policy)
        for policy in ('0.5.0', 'future', '', 0.5, float('nan')):
            with self.subTest(policy=policy), self.assertRaisesRegex(ValueError, 'policy'):
                validate_label_policy_version(policy)
        self.assertEqual(label_schema()['label_policy_version'], '0.5.1')


if __name__ == '__main__':
    unittest.main()
