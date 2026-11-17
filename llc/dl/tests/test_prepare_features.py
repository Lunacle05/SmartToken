import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


class TinyEncoder:
    def __init__(self):
        self.calls = []

    def encode(self, texts, **_kwargs):
        self.calls.extend(texts)
        return np.asarray([[float(len(text))] for text in texts], dtype=np.float32)


class PrepareFeaturesTests(unittest.TestCase):
    def test_preparation_encodes_unique_prompts_without_training(self):
        from dl.prepare_features import prepare_features

        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            data_dir, cache_dir = base / "data", base / "cache"
            data_dir.mkdir()
            pd.DataFrame({"prompt": ["A", "B", "A"]}).to_parquet(data_dir / "records.parquet", index=False)
            encoder = TinyEncoder()
            result = prepare_features(data_dir, cache_dir, encoder=encoder, encoder_id="tiny")
            self.assertEqual(result, {"rows": 3, "unique_prompts": 2, "dimensions": 1})
            self.assertEqual(encoder.calls, ["A", "B"])
            self.assertTrue((cache_dir / "embeddings.npy").exists())


if __name__ == "__main__":
    unittest.main()
