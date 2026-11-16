"""Official frozen V5 asset metadata tests; no hidden dependence on removed V2."""
from pathlib import Path
import hashlib
import unittest
import joblib

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = PROJECT_ROOT / 'ly/models/v5/model_bundle.joblib'
EMBEDDING_PATH = PROJECT_ROOT / 'ly/data/models/task_classifier/sentence_transformer_active_learning_targeted_v1/embedding_model'
ORIGINAL_SHA256 = '7a77d5da5ee721c7c740e4082447d3026b6521d3eac5edb93edb6aa88f03b7d7'

class SentenceTransformerModelTests(unittest.TestCase):
    def test_official_model_bundle_exists(self):
        self.assertTrue(MODEL_PATH.is_file())

    def test_original_encoder_hash_and_config(self):
        weight = EMBEDDING_PATH / 'model.safetensors'
        self.assertTrue(weight.is_file())
        digest=hashlib.sha256()
        with weight.open('rb') as f:
            for chunk in iter(lambda: f.read(8*1024*1024),b''):
                digest.update(chunk)
        self.assertEqual(digest.hexdigest(),ORIGINAL_SHA256)
        for name in ['tokenizer.json','modules.json','config.json','1_Pooling/config.json','2_Normalize/config.json']:
            self.assertTrue((EMBEDDING_PATH/name).is_file(),name)

    def test_official_bundle_metadata(self):
        bundle = joblib.load(MODEL_PATH)
        self.assertEqual(bundle['arch'], 'sentence_transformer')
        ref=Path(bundle['embedding_model_name'])
        local = (PROJECT_ROOT/ref).resolve() if not ref.is_absolute() else ref.resolve()
        self.assertEqual(local, EMBEDDING_PATH.resolve())
        self.assertEqual(len(bundle['estimators']),8)
        self.assertIn('agents',bundle['estimators'])
        self.assertIn('instruction_following',bundle['estimators'])
