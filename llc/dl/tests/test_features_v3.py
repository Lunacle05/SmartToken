import unittest

import numpy as np

from dl.tests.test_features_v2 import WindowEncoder


class FeaturesV3Tests(unittest.TestCase):
    def test_row_specific_features_share_text_without_collapsing_labels(self):
        from dl.features_v3 import encode_labeled_features
        vectors = encode_labeled_features(['same', 'same', 'same'], WindowEncoder(),
                                          dimensions=[['coding'], [], None],
                                          label_sources=['human', 'human', None])
        np.testing.assert_array_equal(vectors[0, :-21], vectors[1, :-21])
        self.assertFalse(np.array_equal(vectors[0], vectors[1]))
        self.assertFalse(np.array_equal(vectors[1], vectors[2]))
        baseline = encode_labeled_features(['same', 'same'], WindowEncoder(),
                                           dimensions=[['coding'], []], label_sources=['human', 'human'],
                                           use_label_features=False)
        self.assertEqual(baseline.shape[1], vectors.shape[1] - 21)
        np.testing.assert_array_equal(baseline[0], baseline[1])

    def test_partial_proxy_mask_and_batch_lengths_are_checked_even_in_ablation(self):
        from dl.features_v3 import encode_labeled_features
        vectors = encode_labeled_features(['same'], WindowEncoder(), dimensions=[['coding']],
                                          label_sources=['dataset_proxy'], dimension_masks=[['coding']])
        self.assertEqual(vectors[0, -20], 1)
        self.assertEqual(vectors[0, -12], 1)  # coding known
        self.assertEqual(vectors[0, -13], 0)  # agents unknown
        for options in [dict(dimensions=[[]]), dict(dimensions=[]),
                        dict(dimensions=[['coding']], label_sources=['dataset_proxy']),
                        dict(dimensions=[['unknown']], label_sources=['human'])]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                encode_labeled_features(['same'], WindowEncoder(), use_label_features=False, **options)


if __name__ == '__main__':
    unittest.main()
