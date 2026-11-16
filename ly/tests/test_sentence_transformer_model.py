"""Artifact checks for the production Sentence Transformer classifier."""

from pathlib import Path
import joblib
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = (
    PROJECT_ROOT
    / "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v2_if_only/model_bundle.joblib"
)
EMBEDDING_PATH = (
    PROJECT_ROOT
    / "ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model"
)


class SentenceTransformerModelTests(unittest.TestCase):
    def test_model_bundle_exists(self):
        self.assertTrue(MODEL_PATH.is_file())

    def test_embedding_model_is_local(self):
        self.assertTrue(EMBEDDING_PATH.is_dir())
        self.assertTrue((EMBEDDING_PATH / "model.safetensors").is_file())
        self.assertTrue((EMBEDDING_PATH / "tokenizer.json").is_file())

    def test_bundle_metadata(self):
        bundle = joblib.load(MODEL_PATH)
        self.assertEqual(bundle["arch"], "sentence_transformer")
        self.assertEqual(
            Path(bundle["embedding_model_name"]).resolve(),
            EMBEDDING_PATH.resolve(),
        )
        self.assertIn("agents", bundle["estimators"])
        self.assertIn("instruction_following", bundle["estimators"])


if __name__ == "__main__":
    unittest.main()
