import tempfile
import unittest
from pathlib import Path

import numpy as np


class RecordingEncoder:
    def __init__(self):
        self.seen = []

    def encode(self, texts, **_kwargs):
        self.seen.extend(texts)
        return np.asarray([[float(len(text)), float(text.startswith("A"))] for text in texts], dtype=np.float32)


class FeatureTests(unittest.TestCase):
    def test_long_prompt_keeps_beginning_and_end(self):
        from dl.features import shorten_prompt

        result = shorten_prompt("A" * 80 + "M" * 100 + "Z" * 80, limit=100)
        self.assertTrue(result.startswith("A" * 50))
        self.assertTrue(result.endswith("Z" * 50))
        self.assertLessEqual(len(result), 105)

    def test_long_prompt_encodes_both_ends_as_separate_segments(self):
        from dl.features import encode_prompt_vectors

        encoder = RecordingEncoder()
        vectors = encode_prompt_vectors(["A" * 120 + "Z" * 120], encoder)
        self.assertEqual(encoder.seen, ["A" * 96, "Z" * 96])
        self.assertEqual(vectors.shape, (1, 2))

    def test_duplicate_prompt_is_encoded_once_and_row_order_is_preserved(self):
        from dl.features import build_embedding_cache

        encoder = RecordingEncoder()
        with tempfile.TemporaryDirectory() as directory:
            embeddings, row_index = build_embedding_cache(["Alpha", "Beta", "Alpha"], encoder, Path(directory), batch_size=2)
            self.assertEqual(encoder.seen, ["Alpha", "Beta"])
            self.assertEqual(row_index.tolist(), [0, 1, 0])
            self.assertEqual(embeddings.shape, (2, 2))
            self.assertEqual(embeddings[row_index].tolist(), [[5.0, 1.0], [4.0, 0.0], [5.0, 1.0]])

    def test_cache_rejects_changed_prompt_order_even_with_same_row_count(self):
        from dl.features import build_embedding_cache, load_embedding_cache

        with tempfile.TemporaryDirectory() as directory:
            build_embedding_cache(["Alpha", "Beta"], RecordingEncoder(), directory)
            with self.assertRaisesRegex(ValueError, "does not match"):
                load_embedding_cache(["Beta", "Alpha"], directory, encoder_id="RecordingEncoder")

    def test_cache_rejects_changed_encoder_revision(self):
        from dl.features import build_embedding_cache, load_embedding_cache

        with tempfile.TemporaryDirectory() as directory:
            build_embedding_cache(["Alpha"], RecordingEncoder(), directory, encoder_revision="first")
            with self.assertRaisesRegex(ValueError, "does not match"):
                load_embedding_cache(["Alpha"], directory, encoder_id="RecordingEncoder", encoder_revision="second")


if __name__ == "__main__":
    unittest.main()
